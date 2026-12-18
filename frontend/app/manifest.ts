import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return { name: "KothaKhata", short_name: "KothaKhata", start_url: "/dashboard", display: "standalone", background_color: "#f5f7f6",
    theme_color: "#0f766e", icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }] };
}
