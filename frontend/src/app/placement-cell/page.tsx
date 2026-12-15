"use client";

import { PageHeader } from "@/components/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { StudentSummary } from "@/lib/api";
import { useApi } from "@/lib/use-api";

/** First placement-cell screen: the list of registered students. Drives and reports come later. */
export default function PlacementCellHome() {
  const { data, error, loading } = useApi<StudentSummary[]>("/students");

  return (
    <>
      <PageHeader title="Placement cell" subtitle="Registered students" />
      <div className="p-8">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Students ({data?.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent>
            {loading && <p className="text-muted-foreground">Loading…</p>}
            {error && <p className="text-destructive">{error}</p>}
            {data && (
              <table className="w-full text-left text-sm">
                <thead className="border-b text-muted-foreground">
                  <tr>
                    <th className="py-2 font-medium">Name</th>
                    <th className="py-2 font-medium">Roll number</th>
                    <th className="py-2 font-medium">Department</th>
                    <th className="py-2 font-medium">Batch</th>
                    <th className="py-2 font-medium">CGPA</th>
                    <th className="py-2 font-medium">Backlogs</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {data.map((s) => (
                    <tr key={s.student_id}>
                      <td className="py-3">
                        <p className="font-medium">{s.full_name}</p>
                        <p className="text-muted-foreground">{s.email}</p>
                      </td>
                      <td className="py-3">{s.roll_number ?? "–"}</td>
                      <td className="py-3">{s.department_code ?? "–"}</td>
                      <td className="py-3">{s.graduation_year ?? "–"}</td>
                      <td className="py-3">{s.cgpa ? Number(s.cgpa) : "–"}</td>
                      <td className="py-3">{s.active_backlogs}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
