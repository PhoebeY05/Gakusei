import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

type Props = {
  title: string;
  description: string;
  plannedFor: string;
};

/**
 * Temporary page used while a feature is scaffolded. Each real page replaces
 * its placeholder in the task that builds it.
 */
export function PlaceholderPage({ title, description, plannedFor }: Props) {
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Coming together</CardTitle>
          <CardDescription>
            This screen is part of the scaffold. It is implemented in{" "}
            {plannedFor}.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="h-24 animate-pulse rounded-md bg-muted"
                aria-hidden
              />
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
