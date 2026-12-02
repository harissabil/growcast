import { Suspense } from "react";
import { LayarDariParams } from "@/components/layar/LayarDariParams";

export default function HalamanLahan({ params }: PageProps<"/lahan/[id]">) {
  return (
    <Suspense>
      <LayarDariParams params={params} />
    </Suspense>
  );
}

export function generateStaticParams() {
  return [{ id: "contoh" }];
}
