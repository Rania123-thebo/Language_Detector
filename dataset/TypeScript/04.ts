function identity<T>(value: T): T {
  return value;
}

const nums: number[] = [1, 2, 3];
const doubled: Array<number> = nums.map((n: number): number => n * 2);
console.log(identity<string>("hi"), doubled);
