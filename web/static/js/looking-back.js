export function lookFrom(path, seen) {
  const at = path.indexOf(seen);
  return { before: path[at - 1], after: path[at + 1] };
}
