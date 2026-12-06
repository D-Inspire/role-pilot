import Image from "next/image";

/** The RolePilot mark (packages/brand/rolepilot-mark.svg). Decorative next to the visible "RolePilot" name. */
export function BrandMark({ size = 28, className = "" }: { size?: number; className?: string }) {
  return <Image src="/brand/rolepilot-mark.svg" alt="" width={size} height={size} unoptimized priority className={className} />;
}
