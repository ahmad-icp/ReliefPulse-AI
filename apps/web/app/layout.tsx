import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
export const metadata: Metadata = { title: "ReliefPulse AI", description: "Human-supervised disaster relief coordination" };
export default function Layout({children}:{children:React.ReactNode}) { return <html lang="en"><body><header className="shell nav"><Link className="brand" href="/">Relief<span>Pulse</span> AI</Link><nav aria-label="Primary"><Link className="secondary-link" href="/status">Track a request</Link> &nbsp; <Link className="secondary-link" href="/field">Field</Link> &nbsp; <Link className="btn" href="/operations">Operations</Link></nav></header><main className="shell">{children}</main></body></html> }
