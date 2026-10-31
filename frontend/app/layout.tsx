import { PwaRegister } from "@/components/pwa-register";
import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { ThemeProvider } from "@/components/theme-provider";
import { AuthProvider } from "@/lib/auth";
import { Toaster } from "@/components/ui/sonner";
import { GalaxyStarsBackground } from "@/components/ui/galaxy-stars";

import "./globals.css";

const inter = Inter({
  variable: "--font-sans",
  subsets: ["latin"],
});

const jetBrainsMono = JetBrains_Mono({
  variable: "--font-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Satark: check, learn, report cyber fraud",
  description:
    "Satark helps citizens, students and office staff check a suspicious message, link or email, learn the warning signs of phishing and cyber fraud, and report an incident quickly, in English, Hindi and Gujarati.",
  
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className={`${inter.variable} ${jetBrainsMono.variable} font-sans antialiased bg-background text-foreground`}>
        <ThemeProvider
          attribute="class"
          defaultTheme="dark"
          forcedTheme="dark"
          enableSystem={false}
          disableTransitionOnChange
        >
          <GalaxyStarsBackground
            starsCount={70}
            starsOpacity={0.42}
            glowIntensity={8}
            movementSpeed={0.14}
            mouseInfluence={55}
            gravityStrength={24}
            className="[filter:blur(3px)]"
          />
          <div className="relative z-10">
            <AuthProvider>
              {children}
            </AuthProvider>
          </div>
          <PwaRegister />
          <Toaster richColors position="top-right" />
        </ThemeProvider>
      </body>
    </html>
  );
}
