package main

func run(in Input) (Result, error) {
	if e := validate(in); e != nil {
		return Result{}, e
	}
	t, e := convert(in)
	if e != nil {
		return Result{}, e
	}
	return report(in, t), nil
}
