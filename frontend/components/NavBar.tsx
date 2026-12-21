"use client";

// View: site navigation. Highlights the current page.
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Meals" },
  { href: "/reactions", label: "Reactions" },
  { href: "/timeline", label: "Timeline" },
  { href: "/insights", label: "Insights" },
];

export default function NavBar() {
  const pathname = usePathname();
  return (
    <nav className="border-b border-zinc-200">
      <div className="mx-auto flex max-w-3xl items-center gap-6 px-6 py-3 text-sm">
        <span className="font-bold">AllerLog</span>
        {LINKS.map((l) => {
          const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
          return (
            <Link
              key={l.href}
              href={l.href}
              aria-current={active ? "page" : undefined}
              className={active ? "font-semibold underline underline-offset-4" : "text-zinc-500 hover:text-zinc-900"}
            >
              {l.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
