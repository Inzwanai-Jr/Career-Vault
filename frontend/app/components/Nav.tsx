"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/app/lib/hooks";

const navItems = [
  { href: "/", label: "Home" },
  { href: "/jobs", label: "Jobs" },
  { href: "/profile", label: "Profile" },
  { href: "/atoms", label: "Achievements" },
  { href: "/import", label: "Import" },
  { href: "/verify", label: "Verify" },
  { href: "/generate", label: "Generate" },
  { href: "/tailor", label: "Tailor" },
  { href: "/export", label: "Export" },
];

export default function Nav() {
  const pathname = usePathname();
  const { data: user } = useAuth();

  const items = user?.role === "recruiter"
    ? [...navItems, { href: "/recruiters", label: "Recruiters" }]
    : navItems;

  return (
    <nav className="nav" role="navigation" aria-label="Main navigation">
      <ul className="nav-list">
        {items.map((item) => (
          <li key={item.href} className="nav-item">
            <Link
              href={item.href}
              className={`nav-link ${pathname === item.href ? "nav-link-active" : ""}`}
              aria-current={pathname === item.href ? "page" : undefined}
            >
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
