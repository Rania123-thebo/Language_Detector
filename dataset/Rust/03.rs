#[derive(Debug)]
struct Point {
    x: f64,
    y: f64,
}

impl Point {
    fn new(x: f64, y: f64) -> Self {
        Point { x, y }
    }

    fn dist(&self) -> f64 {
        (self.x * self.x + self.y * self.y).sqrt()
    }
}
