type Shape = { kind: 'circle'; r: number } | { kind: 'square'; s: number };

export function area(shape: Shape): number {
  switch (shape.kind) {
    case 'circle': return Math.PI * shape.r ** 2;
    case 'square': return shape.s * shape.s;
  }
}
