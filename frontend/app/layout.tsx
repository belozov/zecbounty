import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "./styles.css";
import { Shell } from "./shell";
export const metadata = {
  title: "ZecBounty · Community bounties",
  description: "Fund open-source work and decide together with Zcash.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
