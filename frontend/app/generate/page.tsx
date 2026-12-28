"use client";

import { Suspense } from "react";
import GenerateClient from "./GenerateClient";

export default function GeneratePage() {
  return (
    <Suspense fallback={<div className="page-container"><div className="page-wrapper" style={{ maxWidth: "56rem" }}><div className="card"><div className="card-body"><p style={{ color: "var(--text-muted)" }}>Loading...</p></div></div></div></div>}>
      <GenerateClient />
    </Suspense>
  );
}
