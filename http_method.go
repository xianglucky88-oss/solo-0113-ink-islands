package main

import "net/http"

func method(w http.ResponseWriter, r *http.Request, want string) bool {
	if r.Method == want {
		return true
	}
	w.Header().Set("Allow", want)
	failure(w, http.StatusMethodNotAllowed, "unsupported method")
	return false
}
