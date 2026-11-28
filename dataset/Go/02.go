package main

import (
	"fmt"
	"strings"
)

func shout(s string) string {
	return strings.ToUpper(s) + "!"
}

func main() {
	words := []string{"go", "is", "fun"}
	for _, w := range words {
		fmt.Println(shout(w))
	}
}
