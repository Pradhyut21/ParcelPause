import "@fontsource-variable/inter";
import "@xyflow/react/dist/style.css";
import "./styles.css";

export const metadata = {
  title: "ParcelPause · Support operations",
  description: "Investigate shipping label issues with shared support memory.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
