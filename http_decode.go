package main

import (
	"encoding/json"
	"errors"
	"io"
	"net/http"
)

func readInput(w http.ResponseWriter, r *http.Request) (Input, error) {
	var in Input
	r.Body = http.MaxBytesReader(w, r.Body, 8<<20)
	d := json.NewDecoder(r.Body)
	d.DisallowUnknownFields()
	if e := d.Decode(&in); e != nil {
		return in, e
	}
	var rest any
	if e := d.Decode(&rest); !errors.Is(e, io.EOF) {
		return in, errors.New("expected exactly one JSON value")
	}
	return in, nil
}
