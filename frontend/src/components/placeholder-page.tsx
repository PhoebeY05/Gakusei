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
    <div className="page-container page-container--wide space-y-6">
      <div>
        <h1 className="page-title">{title}</h1>
        <p className="page-description mt-1">{description}</p>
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
                className="h-24 rounded-md bg-muted"
                aria-hidden
              />
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
