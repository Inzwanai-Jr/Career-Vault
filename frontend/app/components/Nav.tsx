"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navItems = [
  { href: "/", label: "Home" },
  { href: "/atoms", label: "Atoms" },
  { href: "/import", label: "Import" },
  { href: "/verify", label: "Verify" },
  { href: "/generate", label: "Generate" },
];

export default function Nav() {
  const pathname = usePathname();

  return (
    <nav style={styles.nav} role="navigation" aria-label="Main navigation">
      <ul style={styles.list}>
        {navItems.map((item) => (
          <li key={item.href} style={styles.item}>
            <Link
              href={item.href}
              style={{
                ...styles.link,
                ...(pathname === item.href ? styles.active : {}),
              }}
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

const styles: Record<string, React.CSSProperties> = {
  nav: {
    position: "sticky",
    top: 0,
    zIndex: 50,
    backgroundColor: "#1a1a1a",
    borderBottom: "1px solid #333",
    padding: "0.75rem 1.5rem",
  },
  list: {
    display: "flex",
    gap: "1.5rem",
    listStyle: "none",
    margin: 0,
    padding: 0,
    maxWidth: "80rem",
    marginLeft: "auto",
    marginRight: "auto",
  },
  item: {
    margin: 0,
  },
  link: {
    color: "#c9c0a8",
    textDecoration: "none",
    fontSize: "0.95rem",
    fontWeight: 500,
    letterSpacing: "0.02em",
    transition: "color 0.15s ease",
    padding: "0.25rem 0",
    borderBottom: "2px solid transparent",
  },
  active: {
    color: "#f5f0e1",
    borderBottomColor: "#d4a843",
  },
};