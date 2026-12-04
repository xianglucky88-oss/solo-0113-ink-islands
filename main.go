package main

import (
	"flag"
	"fmt"
	"log"
	"net/http"
	"time"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:8080", "listen address")
	check := flag.Bool("check", false, "run built-in example checks")
	flag.Parse()
	if *check {
		if err := verify(); err != nil {
			log.Fatal(err)
		}
		fmt.Println("workflow checks passed")
		return
	}
	s := &http.Server{Addr: *addr, Handler: routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second, IdleTimeout: 60 * time.Second}
	log.Printf("%s listening at %s", productName, *addr)
	log.Fatal(s.ListenAndServe())
}
