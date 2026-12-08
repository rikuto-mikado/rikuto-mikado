#!/usr/bin/env python3
"""Generate a self-contained dark-theme Tech Stack SVG with categorized icon tiles.

Zero external runtime dependencies: all icons are embedded directly as vector SVG
so the README never breaks due to third-party badge outages.
"""

from __future__ import annotations

import os
from xml.sax.saxutils import escape

# Each icon is drawn in a 24x24 coordinate space centered inside its tile.
ICONS: dict[str, tuple[str, str, str]] = {
    # key: (Display Label, Accent Color, Inner SVG markup in 24x24 viewBox)
    "ts": (
        "TypeScript",
        "#3178C6",
        '<rect x="2" y="2" width="20" height="20" rx="4" fill="#3178C6"/>'
        '<text x="12.5" y="17.2" text-anchor="middle" font-family="sans-serif" font-size="10.5" font-weight="800" fill="#FFFFFF">TS</text>',
    ),
    "js": (
        "JavaScript",
        "#F7DF1E",
        '<rect x="2" y="2" width="20" height="20" rx="4" fill="#F7DF1E"/>'
        '<text x="13" y="17.2" text-anchor="middle" font-family="sans-serif" font-size="10.5" font-weight="800" fill="#0D1117">JS</text>',
    ),
    "react": (
        "React",
        "#61DAFB",
        '<circle cx="12" cy="12" r="2.1" fill="#61DAFB"/>'
        '<ellipse cx="12" cy="12" rx="9.5" ry="3.8" fill="none" stroke="#61DAFB" stroke-width="1.35"/>'
        '<ellipse cx="12" cy="12" rx="9.5" ry="3.8" fill="none" stroke="#61DAFB" stroke-width="1.35" transform="rotate(60 12 12)"/>'
        '<ellipse cx="12" cy="12" rx="9.5" ry="3.8" fill="none" stroke="#61DAFB" stroke-width="1.35" transform="rotate(120 12 12)"/>',
    ),
    "nextjs": (
        "Next.js",
        "#E6EDF3",
        '<circle cx="12" cy="12" r="9.5" fill="#161B22" stroke="#E6EDF3" stroke-width="1.4"/>'
        '<path d="M8.5 16.5V7.8l8.2 10.6M15.5 7.8v5.5" fill="none" stroke="#E6EDF3" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
    ),
    "html": (
        "HTML5",
        "#E34F26",
        '<path d="M4 3h16l-1.5 15.8L12 21l-6.5-2.2L4 3z" fill="#E34F26"/>'
        '<path d="M12 4.6v14.7l5.2-1.7L18.4 4.6H12z" fill="#EF652A"/>'
        '<path d="M7.8 8.2h8.4l-.3 2.1H9.9l.2 2h5.5l-.5 4.4-3.1.9-3.1-.9-.2-2.2h2l.1 1 1.2.3 1.2-.3.2-1.4H8.3l-.5-5.9z" fill="#FFFFFF"/>',
    ),
    "css": (
        "CSS3",
        "#1572B6",
        '<path d="M4 3h16l-1.5 15.8L12 21l-6.5-2.2L4 3z" fill="#1572B6"/>'
        '<path d="M12 4.6v14.7l5.2-1.7L18.4 4.6H12z" fill="#33A9DC"/>'
        '<path d="M7.8 8.2h8.4l-.4 4.1-.5 4.4-3.3.9-3.3-.9-.2-2.2h2l.1 1 1.4.4 1.4-.4.2-1.6H8.3l-.2-1.9h5.7l.2-1.8H8l-.2-2z" fill="#FFFFFF"/>',
    ),
    "tailwind": (
        "Tailwind",
        "#06B6D4",
        '<path d="M12 6.8c-2.6 0-4.2 1.3-4.9 3.9 1-1.3 2.1-1.8 3.4-1.5.7.2 1.3.7 1.9 1.3 1 1 2.1 2.2 4.6 2.2 2.6 0 4.2-1.3 4.9-3.9-1 1.3-2.1 1.8-3.4 1.5-.7-.2-1.3-.7-1.9-1.3-1-1-2.1-2.2-4.6-2.2zm-4.9 5.9c-2.6 0-4.2 1.3-4.9 3.9 1-1.3 2.1-1.8 3.4-1.5.7.2 1.3.7 1.9 1.3 1 1 2.1 2.2 4.6 2.2 2.6 0 4.2-1.3 4.9-3.9-1 1.3-2.1 1.8-3.4 1.5-.7-.2-1.3-.7-1.9-1.3-1-1-2.1-2.2-4.6-2.2z" fill="#06B6D4"/>',
    ),
    "sass": (
        "Sass",
        "#CC6699",
        '<rect x="2" y="2" width="20" height="20" rx="5" fill="#CC6699" fill-opacity="0.18" stroke="#CC6699" stroke-width="1.3"/>'
        '<text x="12" y="15.8" text-anchor="middle" font-family="Georgia, serif" font-style="italic" font-size="11" font-weight="700" fill="#CC6699">Sass</text>',
    ),
    "vite": (
        "Vite",
        "#646CFF",
        '<path d="M12 21L3.5 5.2 12 7.4l8.5-2.2L12 21z" fill="#646CFF" fill-opacity="0.25" stroke="#646CFF" stroke-width="1.4" stroke-linejoin="round"/>'
        '<path d="M13.3 4L8.6 12.6h3.2L10.7 19l5.3-8.6h-3.1L13.3 4z" fill="#FFCA28"/>',
    ),
    "bootstrap": (
        "Bootstrap",
        "#7952B3",
        '<rect x="2.5" y="2.5" width="19" height="19" rx="4.5" fill="#7952B3"/>'
        '<text x="12" y="16.8" text-anchor="middle" font-family="sans-serif" font-size="13.5" font-weight="700" fill="#FFFFFF">B</text>',
    ),
    "jquery": (
        "jQuery",
        "#0769AD",
        '<path d="M6.5 14.5c2 3.2 6.8 4.4 10.6 2.3M9.5 10.2c1.6 2.4 5.2 3.3 8 1.6M13 6.5c1.1 1.5 3.4 2.1 5.2 1" fill="none" stroke="#3898EC" stroke-width="1.9" stroke-linecap="round"/>',
    ),
    "python": (
        "Python",
        "#3776AB",
        '<path d="M11.8 3.2c-3.4 0-3.2 1.5-3.2 1.5v1.6h3.3v.5H7.2S4.8 6.5 4.8 10.1s2.1 3.4 2.1 3.4h1.3v-1.7s-.1-2.1 2.1-2.1h3.5s2 0 2-1.9V5.1s.3-1.9-4-1.9zm-1.8 1.2a.75.75 0 1 1 0 1.5.75.75 0 0 1 0-1.5z" fill="#3776AB"/>'
        '<path d="M12.2 20.8c3.4 0 3.2-1.5 3.2-1.5v-1.6h-3.3v-.5h4.7s2.4.3 2.4-3.3-2.1-3.4-2.1-3.4h-1.3v1.7s.1 2.1-2.1 2.1h-3.5s-2 0-2 1.9v2.7s-.3 1.9 4 1.9zm1.8-1.2a.75.75 0 1 1 0-1.5.75.75 0 0 1 0 1.5z" fill="#FFD43B"/>',
    ),
    "nodejs": (
        "Node.js",
        "#5FA04E",
        '<path d="M12 2.5l8.2 4.7v9.6L12 21.5l-8.2-4.7V7.2L12 2.5z" fill="#5FA04E" fill-opacity="0.18" stroke="#5FA04E" stroke-width="1.5" stroke-linejoin="round"/>'
        '<text x="12" y="15.2" text-anchor="middle" font-family="sans-serif" font-size="8.2" font-weight="800" fill="#5FA04E">JS</text>',
    ),
    "express": (
        "Express",
        "#E6EDF3",
        '<rect x="2" y="4" width="20" height="16" rx="4" fill="#161B22" stroke="#484F58" stroke-width="1.2"/>'
        '<text x="12" y="15.2" text-anchor="middle" font-family="sans-serif" font-size="9.5" font-weight="400" letter-spacing="-0.5" fill="#E6EDF3">ex</text>',
    ),
    "django": (
        "Django",
        "#44B78B",
        '<rect x="2.5" y="2.5" width="19" height="19" rx="4" fill="#092E20" stroke="#44B78B" stroke-width="1.2"/>'
        '<text x="12" y="16" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="800" fill="#44B78B">dj</text>',
    ),
    "flask": (
        "Flask",
        "#E6EDF3",
        '<path d="M9.5 4h5M10.5 4v4.6L6 17.8a1.6 1.6 0 0 0 1.4 2.2h9.2a1.6 1.6 0 0 0 1.4-2.2l-4.5-9.2V4" fill="none" stroke="#E6EDF3" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M8.3 14.5h7.4l1.5 3.1a.6.6 0 0 1-.5.9H7.3a.6.6 0 0 1-.5-.9l1.5-3.1z" fill="#58A6FF" fill-opacity="0.45"/>',
    ),
    "postgres": (
        "PostgreSQL",
        "#4169E1",
        '<ellipse cx="12" cy="6.2" rx="7" ry="2.8" fill="#4169E1" fill-opacity="0.25" stroke="#58A6FF" stroke-width="1.4"/>'
        '<path d="M5 6.2v11.6c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6.2" fill="none" stroke="#58A6FF" stroke-width="1.4"/>'
        '<path d="M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8" fill="none" stroke="#58A6FF" stroke-width="1.3"/>',
    ),
    "sqlite": (
        "SQLite",
        "#58A6FF",
        '<rect x="3.5" y="3.5" width="17" height="17" rx="3.5" fill="#0F80CC" fill-opacity="0.2" stroke="#38BDF8" stroke-width="1.4"/>'
        '<path d="M16.5 6.5c-4.5 1.2-7.8 4.8-8.8 9.8M11 11.2c2-.5 3.7-1.5 5-3M9.5 14.2c1.8-.3 3.4-1 4.8-2.2" fill="none" stroke="#38BDF8" stroke-width="1.4" stroke-linecap="round"/>',
    ),
    "wordpress": (
        "WordPress",
        "#21759B",
        '<circle cx="12" cy="12" r="9.2" fill="none" stroke="#21759B" stroke-width="1.5"/>'
        '<path d="M6.2 8.2l3.4 9.5 2.4-6.8 2.4 6.8 3.2-9.2" fill="none" stroke="#3898EC" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
    ),
    "docker": (
        "Docker",
        "#2496ED",
        '<rect x="6" y="9" width="2.8" height="2.4" rx="0.4" fill="#2496ED"/>'
        '<rect x="9.4" y="9" width="2.8" height="2.4" rx="0.4" fill="#2496ED"/>'
        '<rect x="12.8" y="9" width="2.8" height="2.4" rx="0.4" fill="#2496ED"/>'
        '<rect x="9.4" y="6" width="2.8" height="2.4" rx="0.4" fill="#2496ED"/>'
        '<rect x="12.8" y="6" width="2.8" height="2.4" rx="0.4" fill="#2496ED"/>'
        '<path d="M3.2 12.6h14.5c1.2 0 2.2-.5 2.8-1.3.4 1.1.2 2.4-.5 3.3-1.4 2.1-4 3.4-7.8 3.4-5.2 0-8.4-2.1-9-5.4z" fill="#2496ED"/>',
    ),
    "gcp": (
        "GCP",
        "#4285F4",
        '<path d="M7.5 17.5h9.5a3.8 3.8 0 0 0 .8-7.5A5.4 5.4 0 0 0 7.4 8.5a4.5 4.5 0 0 0 .1 9z" fill="none" stroke="#4285F4" stroke-width="1.6" stroke-linejoin="round"/>'
        '<circle cx="9.2" cy="13.5" r="1.3" fill="#EA4335"/>'
        '<circle cx="12.5" cy="11.2" r="1.3" fill="#FBBC05"/>'
        '<circle cx="15.2" cy="13.8" r="1.3" fill="#34A853"/>',
    ),
    "vercel": (
        "Vercel",
        "#E6EDF3",
        '<path d="M12 4.2L20.8 19.2H3.2L12 4.2z" fill="#E6EDF3"/>',
    ),
    "git": (
        "Git",
        "#F05032",
        '<circle cx="8" cy="6.5" r="2.1" fill="none" stroke="#F05032" stroke-width="1.6"/>'
        '<circle cx="8" cy="17.5" r="2.1" fill="none" stroke="#F05032" stroke-width="1.6"/>'
        '<circle cx="16.5" cy="12" r="2.1" fill="none" stroke="#F05032" stroke-width="1.6"/>'
        '<path d="M8 8.6v6.8M8 8.6c0 2.5 2 3.4 6.4 3.4" fill="none" stroke="#F05032" stroke-width="1.6" stroke-linecap="round"/>',
    ),
    "github": (
        "GitHub",
        "#E6EDF3",
        '<path d="M12 2.8a9.2 9.2 0 0 0-2.9 17.9c.5.1.6-.2.6-.5v-1.8c-2.6.6-3.1-1.1-3.1-1.1-.4-1.1-1-1.4-1-1.4-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.8.8.1-.6.3-1.1.6-1.3-2.1-.2-4.2-1-4.2-4.6 0-1 .4-1.8 1-2.5-.1-.2-.4-1.2.1-2.4 0 0 .8-.3 2.5.9a8.7 8.7 0 0 1 4.6 0c1.8-1.2 2.5-.9 2.5-.9.5 1.2.2 2.2.1 2.4.6.7 1 1.5 1 2.5 0 3.6-2.2 4.3-4.3 4.6.4.3.7.9.7 1.8v2.7c0 .3.2.6.6.5A9.2 9.2 0 0 0 12 2.8z" fill="#E6EDF3"/>',
    ),
    "vscode": (
        "VS Code",
        "#007ACC",
        '<path d="M16.8 3.5L20.5 5.3v13.4l-3.7 1.8-8.3-7.6-3.7 2.8-1.4-.9 3.2-2.8-3.2-2.8 1.4-.9 3.7 2.8 8.3-7.6z" fill="none" stroke="#0098FF" stroke-width="1.5" stroke-linejoin="round"/>'
        '<path d="M16.8 3.5v17l3.7-1.8V5.3l-3.7-1.8z" fill="#0098FF" fill-opacity="0.35"/>',
    ),
    "figma": (
        "Figma",
        "#F24E1E",
        '<rect x="7.5" y="3" width="4.5" height="6" rx="2.25" fill="#F24E1E"/>'
        '<rect x="12" y="3" width="4.5" height="6" rx="2.25" fill="#FF7262"/>'
        '<rect x="7.5" y="9" width="4.5" height="6" rx="2.25" fill="#A259FF"/>'
        '<circle cx="14.25" cy="12" r="2.25" fill="#1ABCFE"/>'
        '<path d="M7.5 17.25A2.25 2.25 0 0 1 9.75 15H12v2.25a2.25 2.25 0 1 1-4.5 0z" fill="#0ACF83"/>',
    ),
    "postman": (
        "Postman",
        "#FF6C37",
        '<circle cx="12" cy="12" r="9.2" fill="#FF6C37" fill-opacity="0.18" stroke="#FF6C37" stroke-width="1.5"/>'
        '<path d="M8.2 15.8l7.6-7.6M15.8 8.2h-4.6M15.8 8.2v4.6" fill="none" stroke="#FF6C37" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
    ),
}

CATEGORIES: list[tuple[str, list[str]]] = [
    (
        "FRONTEND",
        ["ts", "js", "react", "nextjs", "html", "css", "tailwind", "sass", "vite", "bootstrap", "jquery"],
    ),
    (
        "BACKEND & DATA",
        ["python", "nodejs", "express", "django", "flask", "postgres", "sqlite", "wordpress"],
    ),
    (
        "INFRA & TOOLS",
        ["docker", "gcp", "vercel", "git", "github", "vscode", "figma", "postman"],
    ),
]


def render_tech_stack_svg() -> str:
    width = 900
    pad_x = 24
    tile_w = 68
    tile_h = 66
    gap_x = 10
    section_start_y = 32
    section_step_y = 104
    height = section_start_y + len(CATEGORIES) * section_step_y + 10

    sections_svg: list[str] = []
    for s_idx, (cat_name, keys) in enumerate(CATEGORIES):
        sy = section_start_y + s_idx * section_step_y
        lines = [
            f'  <g transform="translate({pad_x},{sy})">',
            f'    <text class="mono" x="0" y="0" font-size="10.5" letter-spacing="2" fill="#6E7681">{escape(cat_name)}</text>',
        ]
        if s_idx > 0:
            lines.insert(
                0,
                f'  <line x1="{pad_x}" y1="{sy - 20}" x2="{width - pad_x}" y2="{sy - 20}" stroke="#21262D" stroke-width="1"/>',
            )

        for i, key in enumerate(keys):
            label, accent, inner = ICONS[key]
            tx = i * (tile_w + gap_x)
            ty = 12
            lines.append(
                f'    <g transform="translate({tx},{ty})">\n'
                f'      <rect width="{tile_w}" height="{tile_h}" rx="10" fill="#0D1117" stroke="#262C36"/>\n'
                f'      <rect x="18" y="0.5" width="{tile_w - 36}" height="1.5" rx="0.75" fill="{escape(accent)}" fill-opacity="0.65"/>\n'
                f'      <g transform="translate(22,12)">{inner}</g>\n'
                f'      <text class="mono" x="{tile_w / 2:.0f}" y="55" text-anchor="middle" font-size="9" fill="#8B949E">{escape(label)}</text>\n'
                f'    </g>'
            )
        lines.append("  </g>")
        sections_svg.append("\n".join(lines))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Tech Stack: Frontend, Backend and Data, Infra and Tools">
  <defs>
    <linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="#58A6FF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#58A6FF" stop-opacity="0.7"/>
      <stop offset="1" stop-color="#58A6FF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="bg" x1="0" x2="0" y1="0" y2="1">
      <stop offset="0" stop-color="#161B22"/>
      <stop offset="1" stop-color="#0D1117"/>
    </linearGradient>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="url(#bg)" stroke="#30363D"/>
  <rect x="200" y="0" width="500" height="1" fill="url(#edge)"/>

{chr(10).join(sections_svg)}
</svg>
"""


def main() -> int:
    output_path = os.environ.get("OUTPUT_PATH", "assets/tech-stack.svg")
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(render_tech_stack_svg())
    print(f"Generated {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
