package main

import (
	"embed"
	"io/fs"
	"net/http"
)

//go:embed web/*
var frontend embed.FS

func site() http.Handler {
	sub, err := fs.Sub(frontend, "web")
	if err != nil {
		panic(err)
	}
	return http.FileServer(http.FS(sub))
}
