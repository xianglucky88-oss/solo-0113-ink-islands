package main

import "net/http"

func runHandler(w http.ResponseWriter, r *http.Request) {
	if !method(w, r, "POST") {
		return
	}
	in, e := readInput(w, r)
	if e != nil {
		failure(w, 400, e.Error())
		return
	}
	out, e := run(in)
	if e != nil {
		failure(w, 422, e.Error())
		return
	}
	respond(w, 200, out)
}
