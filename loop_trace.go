package main

import (
	"fmt"
	"sort"
)

func trace(es []Edge) ([][]Point, error) {
	sort.Slice(es, func(i, j int) bool {
		a, b := es[i], es[j]
		if a.A.Y != b.A.Y {
			return a.A.Y < b.A.Y
		}
		if a.A.X != b.A.X {
			return a.A.X < b.A.X
		}
		if a.B.Y != b.B.Y {
			return a.B.Y < b.B.Y
		}
		return a.B.X < b.B.X
	})
	next := map[Point][]int{}
	for i, e := range es {
		next[e.A] = append(next[e.A], i)
	}
	visited := make([]bool, len(es))
	loops := [][]Point{}
	for start, e := range es {
		if visited[start] {
			continue
		}
		current := start
		path := []Point{e.A}
		for {
			edge := es[current]
			visited[current] = true
			if edge.B == e.A {
				break
			}
			path = append(path, edge.B)
			best, priority := -1, 4
			for _, i := range next[edge.B] {
				if !visited[i] {
					p := turnPriority(edge, es[i])
					if p < priority {
						best, priority = i, p
					}
				}
			}
			if best < 0 {
				return nil, fmt.Errorf("open boundary at %v", edge.B)
			}
			current = best
		}
		if len(path) < 4 {
			return nil, fmt.Errorf("degenerate loop")
		}
		loops = append(loops, path)
	}
	return loops, nil
}
