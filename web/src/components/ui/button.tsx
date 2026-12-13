import { Slot } from "@radix-ui/react-slot";
import { type VariantProps, cva } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const button = cva(
  "inline-flex cursor-pointer items-center justify-center font-semibold transition-[background-color,box-shadow,transform] duration-200 active:translate-y-px disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        solid: "bg-ink text-paper shadow-[0_10px_24px_-10px_var(--color-ink)] hover:bg-ink-soft",
        quiet: "bg-white/70 text-ink ring-1 ring-ink/10 hover:bg-white",
      },
      size: { lg: "h-14 rounded-[1.15rem] px-8 text-lg", sm: "min-h-11 rounded-2xl px-4 py-2 text-[0.95rem]" },
    },
    defaultVariants: { variant: "solid", size: "lg" },
  },
);

type Props = ComponentProps<"button"> & VariantProps<typeof button> & { asChild?: boolean };

export function Button({ className, variant, size, asChild, ...props }: Props) {
  const Tag = asChild ? Slot : "button";
  return <Tag className={cn(button({ variant, size }), className)} {...props} />;
}
