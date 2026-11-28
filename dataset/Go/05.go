package main

import (
	"errors"
	"fmt"
)

func div(a, b int) (int, error) {
	if b == 0 {
		return 0, errors.New("divide by zero")
	}
	return a / b, nil
}

func main() {
	defer fmt.Println("bye")
	if _, err := div(1, 0); err != nil {
		fmt.Println(err)
	}
}
