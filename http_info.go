package main

import "net/http"

func infoHandler(w http.ResponseWriter, r *http.Request) {
	if method(w, r, "GET") {
		respond(w, 200, map[string]any{"name": productName, "description": productDescription, "fields": fieldLabels})
	}
}
