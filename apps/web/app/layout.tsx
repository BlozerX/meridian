import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Meridian · Enterprise Intelligence",
  description: "Evidence-backed investigations over synthetic enterprise data",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
