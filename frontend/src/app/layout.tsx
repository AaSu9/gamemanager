import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SportsWeek Manager — Annual College Sports Week",
  description:
    "Official tournament management platform for fixtures, live scores, brackets, rankings, medal tally, and awards.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
