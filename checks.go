package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
)

func verify() error {
	if err := domainChecks(); err != nil {
		return err
	}
	if err := planGeometryChecks(); err != nil {
		return err
	}
	if err := acceptanceChecks(); err != nil {
		return err
	}
	r := routes()
	for _, path := range []string{"/", "/app.js", "/api/demo", "/api/info"} {
		w := httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest("GET", path, nil))
		if w.Code != 200 {
			return fmt.Errorf("%s status %d", path, w.Code)
		}
	}
	raw, _ := json.Marshal(demo())
	w := httptest.NewRecorder()
	r.ServeHTTP(w, httptest.NewRequest("POST", "/api/run", bytes.NewReader(raw)))
	if w.Code != http.StatusOK {
		return fmt.Errorf("run HTTP %d: %s", w.Code, w.Body.String())
	}
	var out Result
	if err := json.Unmarshal(w.Body.Bytes(), &out); err != nil || len(out.Artifacts) == 0 || len(out.Metrics) == 0 || out.Preview == "" {
		return fmt.Errorf("incomplete result: %v", err)
	}
	for _, b := range []string{`{`, `{"unknown":1}`, `{} {}`} {
		w = httptest.NewRecorder()
		r.ServeHTTP(w, httptest.NewRequest("POST", "/api/run", bytes.NewBufferString(b)))
		if w.Code != 400 {
			return fmt.Errorf("invalid request status %d", w.Code)
		}
	}
	return nil
}
