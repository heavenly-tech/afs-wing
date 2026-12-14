// Shared Typst report template for flutter-suppression.
// Compatible with Typst >= 0.13. Compile with `--root .` from the repo top.

#let fmt(val, digits: 2) = {
  if val == none {
    "—"
  } else {
    let factor = calc.pow(10, digits)
    let scaled = int(calc.round(calc.abs(val) * factor))
    let sign = if val < 0 and scaled > 0 { "-" } else { "" }
    if digits == 0 {
      sign + str(scaled)
    } else {
      let int_part = calc.quo(scaled, int(factor))
      let frac_part = calc.rem(scaled, int(factor))
      let frac_str = str(frac_part)
      if frac_str.len() < digits {
        frac_str = ("0" * (digits - frac_str.len())) + frac_str
      }
      sign + str(int_part) + "." + frac_str
    }
  }
}

#let fmt_pct(val, digits: 1) = {
  if val == none {
    "—"
  } else {
    let factor = calc.pow(10, digits)
    let scaled = int(calc.round(calc.abs(val) * factor))
    let prefix = if val > 0 and scaled > 0 { "+" } else { "" }
    prefix + fmt(val, digits: digits) + "%"
  }
}

#let report(
  title: "",
  subtitle: none,
  stage: none,
  body,
) = {
  let build_date = sys.inputs.at(
    "build_date",
    default: datetime.today().display("[year]-[month]-[day]"),
  )

  set document(
    title: title,
    author: "afs-wing (heavenly-tech)",
  )

  set page(
    paper: "a4",
    margin: (x: 20mm, y: 22mm),
    header: context {
      if counter(page).get().first() > 1 {
        set text(size: 8.5pt, fill: luma(100))
        grid(
          columns: (1fr, auto),
          [#title],
          [#if stage != none { stage } else { "" }],
        )
        line(length: 100%, stroke: 0.4pt + luma(180))
      }
    },
    footer: context {
      line(length: 100%, stroke: 0.4pt + luma(180))
      v(2pt)
      set text(size: 8.5pt, fill: luma(100))
      grid(
        columns: (1fr, auto),
        [afs-wing project],
        [Page #counter(page).display("1 / 1", both: true)],
      )
    },
  )

  set text(
    font: ("DejaVu Sans", "Liberation Sans", "New Computer Modern"),
    size: 10pt,
    fill: luma(25),
  )

  set par(
    justify: false,
    leading: 0.65em,
    spacing: 0.9em,
  )

  set heading(numbering: "1.1")
  show heading.where(level: 1): it => {
    v(10pt, weak: true)
    text(size: 13pt, weight: "bold", it)
    v(4pt, weak: true)
  }
  show heading.where(level: 2): it => {
    v(7pt, weak: true)
    text(size: 11pt, weight: "bold", it)
    v(3pt, weak: true)
  }

  show table: set text(size: 8.5pt)
  set table(
    inset: (x: 5pt, y: 4pt),
    stroke: (x, y) => (
      top: if y == 0 { 1pt + luma(40) } else if y == 1 { 0.6pt + luma(80) } else { 0.3pt + luma(210) },
      bottom: 0.5pt + luma(120),
      left: none,
      right: none,
    ),
    fill: (_, y) => if y == 0 { luma(238) } else { none },
  )

  // Title block
  block(
    width: 100%,
    inset: (bottom: 10pt),
    stroke: (bottom: 1pt + luma(40)),
  )[
    #if stage != none {
      text(size: 9pt, weight: "bold", fill: luma(90), upper(stage))
      v(2pt)
    }
    #text(size: 17pt, weight: "bold")[#title]
    #if subtitle != none {
      v(2pt)
      text(size: 10.5pt, fill: luma(70))[#subtitle]
    }
    #v(6pt)
    #text(size: 9pt, fill: luma(80))[
      flutter-suppression project #h(1.2em) | #h(1.2em) Built #build_date
    ]
  ]

  v(6pt)
  body
  pagebreak(weak: true)
  heading(level: 1, numbering: none)[References]
  bibliography("/common/refs.bib", style: "ieee")
}
