import { createFileRoute } from "@tanstack/react-router";
import { Plus, BookCopy } from "lucide-react";
import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Btn,
  Table,
  td,
  SearchInput,
} from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/inventory")({
  head: () => ({
    meta: [
      { title: "Local Inventory — Aalto Commons" },
      {
        name: "description",
        content: "Manage physical copies held at your campus.",
      },
      { property: "og:title", content: "Local Inventory — Aalto Commons" },
      {
        property: "og:description",
        content: "Manage physical copies at your campus.",
      },
    ],
  }),
  component: Page,
});

function Page() {
  return (
    <AppShell
      role="librarian"
      title="Local inventory"
      subtitle="Physical copies owned by your assigned campus."
      actions={
        <Btn disabled>
          <Plus className="h-4 w-4" />
          Register copy
        </Btn>
      }
    >
      <Card>
        <CardHeader
          title="Physical copies"
          desc="Inventory records belonging to your campus."
          right={<Badge tone="muted">Awaiting API</Badge>}
        />
        <div className="border-b p-4">
          <SearchInput
            placeholder="Search by title, ISBN or copy ID…"
            value=""
            onChange={() => undefined}
          />
        </div>
        <Table head={["Title", "Copy ID", "Shelf location", "Condition", "Status", ""]}>
          <tr>
            <td className={td} colSpan={6}>
              <div className="flex flex-col items-center gap-2 py-8 text-center">
                <BookCopy className="h-7 w-7 text-muted-foreground" />
                <span className="font-medium">No inventory data available</span>
                <span className="text-xs text-muted-foreground">
                  Connect the inventory API to display physical copies.
                </span>
              </div>
            </td>
          </tr>
        </Table>
      </Card>
    </AppShell>
  );
}
