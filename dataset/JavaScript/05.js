class Counter {
  constructor() {
    this.count = 0;
  }
  inc() {
    this.count++;
    return this;
  }
}
let c = new Counter();
console.log(c.inc().inc().count === 2);
