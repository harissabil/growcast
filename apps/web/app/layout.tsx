import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "Growcast — Studio Simulasi Lahan 3D & AI",
  description: "Simulasi rencana tanam 3D untuk lahan tidur di Jawa Barat",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id" className={jakarta.className}>
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}
