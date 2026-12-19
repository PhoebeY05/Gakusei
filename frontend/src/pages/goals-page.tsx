import { PiggyBank } from "lucide-react";
import { useState } from "react";

import { useDashboard } from "@/api/hooks";
import {
  useContributeEmergency,
  useSetEmergencyTarget,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatMoney, toMinorUnits } from "@/lib/money";

export function GoalsPage() {
  const dash = useDashboard();
  const contribute = useContributeEmergency();
  const setTarget = useSetEmergencyTarget();
  const [targetInput, setTargetInput] = useState("");
  const [contributeInput, setContributeInput] = useState("");

  const goal = dash.data?.emergency;
  const pct =
    goal && goal.target_eur_minor > 0
      ? Math.min(100, (goal.contributed_eur_minor / goal.target_eur_minor) * 100)
      : 0;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Goals</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Your emergency fund and other savings goals.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle as="h2" className="flex items-center gap-2">
            <PiggyBank className="size-4 text-cat-emergency" />
            Emergency fund
          </CardTitle>
          <CardDescription>
            Money set aside, not counted as spending. Even €10 a week adds up.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {goal && (
            <>
              <div>
                <p className="text-3xl font-semibold tabular-nums">
                  {formatMoney(goal.contributed_eur_minor, "EUR")}
                </p>
                {goal.target_eur_minor > 0 && (
                  <>
                    <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full bg-cat-emergency"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <p className="mt-1 text-sm text-muted-foreground tabular-nums">
                      {Math.round(pct)}% of{" "}
                      {formatMoney(goal.target_eur_minor, "EUR")}
                    </p>
                  </>
                )}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <form
                  className="space-y-1.5"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const m = toMinorUnits(contributeInput);
                    if (m && m > 0) {
                      contribute.mutate(m);
                      setContributeInput("");
                    }
                  }}
                >
                  <Label htmlFor="contribute">Add a contribution</Label>
                  <div className="flex gap-2">
                    <Input
                      id="contribute"
                      inputMode="decimal"
                      placeholder="10.00"
                      value={contributeInput}
                      onChange={(e) => setContributeInput(e.target.value)}
                    />
                    <Button type="submit" disabled={contribute.isPending}>
                      Add
                    </Button>
                  </div>
                </form>

                <form
                  className="space-y-1.5"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const m = toMinorUnits(targetInput);
                    if (m !== null) {
                      setTarget.mutate(m);
                      setTargetInput("");
                    }
                  }}
                >
                  <Label htmlFor="target">Set a target</Label>
                  <div className="flex gap-2">
                    <Input
                      id="target"
                      inputMode="decimal"
                      placeholder="500.00"
                      value={targetInput}
                      onChange={(e) => setTargetInput(e.target.value)}
                    />
                    <Button
                      type="submit"
                      variant="outline"
                      disabled={setTarget.isPending}
                    >
                      Set
                    </Button>
                  </div>
                </form>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
