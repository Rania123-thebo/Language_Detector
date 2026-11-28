const nums = [1, 2, 3];

function total(list) {
  return list.reduce((a, b) => a + b, 0);
}

console.log("Sum:", total(nums));
