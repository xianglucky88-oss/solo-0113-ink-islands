package main

import (
	"encoding/json"
	"fmt"
)

// Point is a grid vertex / cell coordinate.  Its JSON form is the compact
// [x,y] array (while still accepting the legacy {"X":x,"Y":y} object form on
// input), so the HTTP plan contract is directly consumable by scripts and the
// browser without shape conversion.
func (p Point) MarshalJSON() ([]byte, error) {
	return []byte(fmt.Sprintf("[%d,%d]", p.X, p.Y)), nil
}

func (p *Point) UnmarshalJSON(b []byte) error {
	var arr []int
	if err := json.Unmarshal(b, &arr); err == nil && len(arr) == 2 {
		p.X, p.Y = arr[0], arr[1]
		return nil
	}
	var obj struct {
		X int `json:"X"`
		Y int `json:"Y"`
	}
	if err := json.Unmarshal(b, &obj); err != nil {
		return err
	}
	p.X, p.Y = obj.X, obj.Y
	return nil
}
