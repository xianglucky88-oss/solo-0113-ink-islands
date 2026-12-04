package main

import (
	"encoding/base64"
	"encoding/json"
)

func artifact(name, mime string, b []byte) Artifact {
	return Artifact{name, mime, base64.StdEncoding.EncodeToString(b)}
}
func jsonArtifact(name string, v any) Artifact {
	b, e := json.MarshalIndent(v, "", "  ")
	if e != nil {
		return artifact(name, "application/json", []byte("null"))
	}
	return artifact(name, "application/json", b)
}
