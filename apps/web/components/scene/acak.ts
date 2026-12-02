// Bilangan acak berbiji (Park-Miller) supaya scene sama setiap kali dimuat.

export function acak(biji = 7): () => number {
  let s = biji % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}
