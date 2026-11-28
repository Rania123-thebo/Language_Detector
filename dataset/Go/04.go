package main

import "fmt"

func worker(jobs <-chan int, done chan<- bool) {
	for j := range jobs {
		fmt.Println("job", j)
	}
	done <- true
}

func main() {
	jobs := make(chan int, 3)
	done := make(chan bool)
	go worker(jobs, done)
	jobs <- 1
	close(jobs)
	<-done
}
