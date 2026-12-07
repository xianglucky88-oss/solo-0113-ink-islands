package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
)

func readPlanRequest(w http.ResponseWriter, r *http.Request) (PlanRequest, error) {
	var req PlanRequest
	r.Body = http.MaxBytesReader(w, r.Body, 8<<20)
	d := json.NewDecoder(r.Body)
	if e := d.Decode(&req); e != nil {
		return req, e
	}
	var rest any
	if e := d.Decode(&rest); !errors.Is(e, io.EOF) {
		return req, errors.New("expected exactly one JSON value")
	}
	return req, nil
}

func planDemoHandler(w http.ResponseWriter, r *http.Request) {
	if !method(w, r, http.MethodGet) {
		return
	}
	respond(w, 200, acceptanceRequest())
}

func planRunHandler(w http.ResponseWriter, r *http.Request) {
	if !method(w, r, http.MethodPost) {
		return
	}
	req, e := readPlanRequest(w, r)
	if e != nil {
		failure(w, 400, e.Error())
		return
	}
	out, e := SolvePlan(req)
	if e != nil {
		failure(w, 422, e.Error())
		return
	}
	respond(w, 200, out)
}

func planAcceptanceHandler(w http.ResponseWriter, r *http.Request) {
	if !method(w, r, http.MethodGet) {
		return
	}
	ar, e := runAcceptanceSuite()
	if e != nil {
		failure(w, 500, e.Error())
		return
	}
	respond(w, 200, ar)
}

// acceptanceHTTPChecks exercises the new endpoints through the real router.
func acceptanceHTTPChecks() error {
	r := routes()
	// GET /api/plan-demo returns the canonical request.
	w := httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/api/plan-demo", nil))
	if w.Code != 200 {
		return errf("plan-demo status %d: %s", w.Code, w.Body.String())
	}
	var req PlanRequest
	if e := json.Unmarshal(w.Body.Bytes(), &req); e != nil {
		return e
	}
	raw, _ := json.Marshal(req)
	// POST /api/plan solves it and ships an SVG artifact.
	w = httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodPost, "/api/plan", bytes.NewReader(raw)))
	if w.Code != 200 {
		return errf("plan run status %d: %s", w.Code, w.Body.String())
	}
	var out PlanResult
	if e := json.Unmarshal(w.Body.Bytes(), &out); e != nil {
		return e
	}
	if !out.OK || len(out.Artifacts) == 0 || out.SVG == "" {
		return errf("plan result incomplete: ok=%v artifacts=%d svg=%d", out.OK, len(out.Artifacts), len(out.SVG))
	}
	if !bytes.Contains([]byte(out.SVG), []byte(`fill-rule="nonzero"`)) {
		return errf("plan SVG missing nonzero fill rule")
	}
	// GET /api/plan-acceptance returns the full pinned suite.
	w = httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/api/plan-acceptance", nil))
	if w.Code != 200 {
		return errf("plan-acceptance status %d: %s", w.Code, w.Body.String())
	}
	var ar AcceptanceResult
	if e := json.Unmarshal(w.Body.Bytes(), &ar); e != nil {
		return e
	}
	if !ar.OK || ar.Plan == nil || !ar.Plan.OK {
		return errf("acceptance HTTP suite not OK")
	}
	// Bad JSON must be a 400.
	w = httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest(http.MethodPost, "/api/plan", bytes.NewBufferString(`{not json`)))
	if w.Code != 400 {
		return errf("bad plan json status %d", w.Code)
	}
	return nil
}

func errf(format string, args ...any) error {
	return fmt.Errorf(format, args...)
}
