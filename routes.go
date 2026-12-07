package main

import "net/http"

func routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("/api/demo", demoHandler)
	m.HandleFunc("/api/run", runHandler)
	m.HandleFunc("/api/info", infoHandler)
	m.HandleFunc("/api/plan", planRunHandler)
	m.HandleFunc("/api/plan-demo", planDemoHandler)
	m.HandleFunc("/api/plan-acceptance", planAcceptanceHandler)
	m.Handle("/", site())
	return m
}
