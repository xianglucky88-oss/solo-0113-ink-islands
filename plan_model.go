package main

// Constrained short-path planning for designated ink islands.
//
// The planner consumes the SAME original workflow as the baseline workbench:
// threshold -> 4-connected components -> cell-boundary edges -> turn-priority
// loop tracing -> collinear flattening.  Candidates may only delete vertices
// from those flattened contour loops; surviving vertices keep cyclic order.
//
// Every candidate is judged by the exact pixel-center fill rule of the
// finished SVG path (nonzero winding, center exactly on an edge counts as
// ink).  Hard constraints:
//   - every circled outer corner anchor survives;
//   - each circled white-pixel group stays strictly inside its original hole;
//   - distinct original holes stay separate and every hole ring stays inside
//     the ORIGINAL outer ring;
//   - no candidate ring self-contacts and no two rings of the same island or
//     of neighbouring islands newly intersect or touch;
//   - a candidate must not cover any original black cell of another island;
//   - per-island finished vertex cap and pixel flip cap.
// Objective (lexicographic): maximize cells equal to the original image
// (equiv. minimize total flips for the decomposed object accounting), then
// fewer finished vertices.

// HoleMarkGroup is a circled group of white pixels that must remain in the
// same original white hole identified by Hole (index among the island's
// negative-area loops in traced order).
type HoleMarkGroup struct {
	Hole   int     `json:"hole"`
	Pixels []Point `json:"pixels"` // pixel CELL coordinates; center is (x+0.5,y+0.5)
	Label  string  `json:"label,omitempty"`
}

// IslandSpec carries the draftsman's circles and the per-island budgets.
type IslandSpec struct {
	ID          int             `json:"id"`
	Anchors     []Point         `json:"anchors"`     // circled outer corners that must stay
	HoleGroups  []HoleMarkGroup `json:"holeGroups"`  // circled white-pixel groups
	MaxVertices int             `json:"maxVertices"` // cap on total finished loop vertices
	MaxFlips    int             `json:"maxFlips"`    // cap on black<->white pixel centers
	Label       string          `json:"label,omitempty"`
}

// PlanRequest is the input to /api/plan.  Pixels are the original gray draft.
type PlanRequest struct {
	Name      string       `json:"name,omitempty"`
	Pixels    [][]int      `json:"pixels"`
	Threshold int          `json:"threshold"`
	MinArea   int          `json:"minArea"`
	Invert    bool         `json:"invert"`
	Islands   []IslandSpec `json:"islands"`
	// Relax flags are used by the acceptance analysis ("drop only one cap").
	RelaxVertices bool `json:"relaxVertices,omitempty"`
	RelaxFlips    bool `json:"relaxFlips,omitempty"`
}

// Deletion identifies one deleted contour vertex.
type Deletion struct {
	Loop  int   `json:"loop"`
	Index int   `json:"index"`
	Point Point `json:"point"`
}

// IslandPlan is the solved (or diagnosed) result for one island.
type IslandPlan struct {
	ID              int        `json:"id"`
	Label           string     `json:"label,omitempty"`
	Feasible        bool       `json:"feasible"`
	Reason          string     `json:"reason,omitempty"`
	OriginalPoints  int        `json:"originalPoints"`
	FinalPoints     int        `json:"finalPoints"`
	Deleted         []Deletion `json:"deleted"`
	Flips           int        `json:"flips"`
	BlackLost       int        `json:"blackLost"`   // original black -> path white (漏墨)
	WhiteGained     int        `json:"whiteGained"` // original white -> path black (外溢)
	SameColor       int        `json:"sameColor"`
	MaxVertices     int        `json:"maxVertices"`
	MaxFlips        int        `json:"maxFlips"`
	RelaxVertices   bool       `json:"relaxVertices"`
	RelaxFlips      bool       `json:"relaxFlips"`
	Loops           [][]Point  `json:"loops"` // chosen finished loops (for export/evidence)
	FlipPixels      []Point    `json:"flipPixels,omitempty"`
	BlackLostPixels []Point    `json:"blackLostPixels,omitempty"`
	WhiteGainPixels []Point    `json:"whiteGainPixels,omitempty"`
}

// ScenarioVerdict reports one constraint-group feasibility / relaxation run.
type ScenarioVerdict struct {
	Name          string       `json:"name"`
	Feasible      bool         `json:"feasible"`
	RelaxVertices bool         `json:"relaxVertices"`
	RelaxFlips    bool         `json:"relaxFlips"`
	TotalFlips    int          `json:"totalFlips"`
	TotalPoints   int          `json:"totalPoints"`
	Islands       []IslandPlan `json:"islands"`
	Diagnostic    string       `json:"diagnostic,omitempty"`
}

// TrapPointResult documents one locally-minimal deletion point checked alone.
type TrapPointResult struct {
	Deletion    Deletion `json:"deletion"`
	Flips       int      `json:"flips"`
	FinalPoints int      `json:"finalPoints"`
	SoloOK      bool     `json:"soloOk"`
	Reasons     []string `json:"reasons,omitempty"`
}

// TrapAnalysis captures the "each minimal deletion qualifies alone but the
// combination overruns or closes the hole" acceptance case.
type TrapAnalysis struct {
	Name         string            `json:"name"`
	Points       []TrapPointResult `json:"points"`
	ComboOK      bool              `json:"comboOk"`
	ComboFlips   int               `json:"comboFlips"`
	ComboPoints  int               `json:"comboPoints"`
	ComboReasons []string          `json:"comboReasons"`
	// BestFeasible is the joint optimum inside the compressed budget.
	Best *ScenarioVerdict `json:"best,omitempty"`
}

// PlanResult is the full response of /api/plan and the -check acceptance run.
type PlanResult struct {
	OK            bool               `json:"ok"`
	Name          string             `json:"name"`
	W             int                `json:"w"`
	H             int                `json:"h"`
	Foreground    int                `json:"foreground"`
	Islands       []IslandPlan       `json:"islands"`
	TotalFlips    int                `json:"totalFlips"`
	TotalPoints   int                `json:"totalPoints"`
	SameColor     int                `json:"sameColor"`
	OriginalColor int                `json:"originalColor"`
	SVG           string             `json:"svg"`
	Artifacts     []Artifact         `json:"artifacts"`
	Scenarios     []*ScenarioVerdict `json:"scenarios,omitempty"`
	Traps         []TrapAnalysis     `json:"traps,omitempty"`
	Report        []string           `json:"report"`
}
