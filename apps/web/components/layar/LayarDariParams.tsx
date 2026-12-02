"use client";

import { use } from "react";
import { LayarUtama } from "./LayarUtama";

export function LayarDariParams({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <LayarUtama id={id} />;
}
