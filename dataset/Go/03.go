package store

type Item struct {
	Name  string
	Price float64
}

func (i *Item) Discount(p float64) {
	i.Price = i.Price * (1 - p)
}
