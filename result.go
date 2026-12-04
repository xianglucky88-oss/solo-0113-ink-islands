package main

type Metric struct {
	Label string `json:"label"`
	Value string `json:"value"`
}
type Artifact struct {
	Name string `json:"name"`
	MIME string `json:"mime"`
	Data string `json:"data"`
}
type Result struct {
	Metrics   []Metric   `json:"metrics"`
	Columns   []string   `json:"columns"`
	Rows      [][]string `json:"rows"`
	Preview   string     `json:"preview"`
	Artifacts []Artifact `json:"artifacts"`
}
