ch := make(chan int)
go func() { ch <- 1 }()
v := <-ch
