package main

import "net/http"

func demoHandler(w http.ResponseWriter, r *http.Request) {
	if method(w, r, "GET") {
		respond(w, 200, demo())
	}
}
