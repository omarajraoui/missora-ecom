import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Product Radar · Recherche e-commerce",
  description: "Des pistes sourcées, des chiffres vérifiables et une décision à la fois. Ton espace de recherche e-commerce.",
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fr">
      <body className="antialiased">{children}</body>
    </html>
  );
}
