import "./globals.css";
export const metadata = {
  title: "Owner Desk · DealPilot AI",
  description: "Godavari Events wedding business command centre",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
