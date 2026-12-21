// "Cozy trading desk": deep teal with gold, graph-paper feel, finance symbols.
export const C = {
  bg: "#082424",
  panel: "#0e3434",
  panel2: "#134343",
  line: "#1f5a5a",
  text: "#f4ecd8",
  dim: "#a9c3bd",
  gold: "#d9a92b",
  gold2: "#f2c94c",
  green: "#3ecf8e",
  coral: "#ff7a6b",
  ink: "#082424",
};

export const QUOTES = [
  "Wrong answers are your highest-yield assets. Revise them first.",
  "Compound interest works on knowledge too: one topic a day, every day.",
  "The repo rate of discipline: borrow time from distractions, repay it with revision.",
  "Volatility in mock scores is normal. The trend line is what clears Phase 2.",
  "Diversify your portfolio: one RBI topic, one scheme, one static GK fact.",
  "Your future self is the best-rated counterparty. Don't default on today's test.",
  "Liquidity of memory comes from revision, not from re-reading.",
  "Every note read is a deposit. Every test is the audit.",
];

export const quoteOfDay = () => QUOTES[Math.floor(Date.now() / 86400000) % QUOTES.length];
