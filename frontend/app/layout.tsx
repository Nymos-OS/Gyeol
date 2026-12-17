import "./globals.css";

export const metadata = { title: "cinemood", description: "분위기로 영화 찾기" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
