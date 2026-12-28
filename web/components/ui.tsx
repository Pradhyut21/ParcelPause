import { Dialog, Slot } from "radix-ui";
import { cva } from "class-variance-authority";
import { X } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

const styles = cva("button", {
  variants: {
    variant: {
      primary: "primary",
      secondary: "secondary",
      plain: "plain",
      danger: "danger",
    },
  },
  defaultVariants: { variant: "secondary" },
});
export function Button({
  variant,
  asChild,
  className,
  ...props
}: ComponentProps<"button"> & {
  asChild?: boolean;
  variant?: "primary" | "secondary" | "danger" | "plain";
}) {
  const Comp = asChild ? Slot.Root : "button";
  return <Comp className={styles({ variant, className })} {...props} />;
}
export function Drawer({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(v) => {
        if (!v) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="drawer" aria-describedby={undefined}>
          <div className="spread mb-6">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close aria-label="Close panel" className="iconBtn">
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
