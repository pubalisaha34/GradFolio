"use client";

/**
 * Department-wise placement report (FR-P6). "Placed" means the student holds at least
 * one offer they have not declined; CTC figures use each placed student's best offer.
 * Both reports download as CSV files that open in Excel.
 */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { DepartmentChart } from "@/components/dashboard/department-chart";
import { ErrorText, Field, Select, TableWrap, Td, Th, num } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { downloadFile, type DepartmentReportRow } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function ReportsPage() {
  const [batch, setBatch] = useState("");
  const query = batch ? `?graduation_year=${batch}` : "";
  const { data, error } = useApi<DepartmentReportRow[]>(`/placement/reports/departments${query}`);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const year = new Date().getFullYear();
  const batches = [year - 1, year, year + 1, year + 2];

  const totals = data?.reduce(
    (t, r) => ({ students: t.students + r.students, placed: t.placed + r.placed, offers: t.offers + r.offers }),
    { students: 0, placed: 0, offers: 0 },
  );

  const download = (path: string, name: string) => downloadFile(path, name).catch((e) => setDownloadError(e.message));

  return (
    <>
      <PageHeader
        title="Reports"
        subtitle="Placement figures computed straight from the data, no hand-compiled sheets."
        actions={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => download(`/placement/reports/departments.csv${query}`, "placement-by-department.csv")}>
              Department report (CSV)
            </Button>
            <Button variant="outline" onClick={() => download("/placement/reports/offers.csv", "offers.csv")}>
              Offers (CSV)
            </Button>
          </div>
        }
      />
      <div className="flex flex-col gap-6 p-8">
        <ErrorText>{error || downloadError}</ErrorText>
        <Field label="Batch" className="w-56">
          <Select value={batch} onChange={(e) => setBatch(e.target.value)}>
            <option value="">All batches</option>
            {batches.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </Select>
        </Field>
        {data && totals && (
          <div className="grid gap-6 xl:grid-cols-[2fr_3fr]">
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Placed, by department</CardTitle>
                <CardDescription>
                  {totals.placed} of {totals.students} students placed overall
                  {totals.students ? ` (${Math.round((100 * totals.placed) / totals.students)}%)` : ""}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <DepartmentChart rows={data} />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Department-wise report</CardTitle>
                <CardDescription>CTC in lakh per annum, from each placed student&apos;s best offer.</CardDescription>
              </CardHeader>
              <CardContent>
                <TableWrap>
                  <thead className="bg-muted/60">
                    <tr>
                      <Th>Department</Th>
                      <Th className="text-right">Students</Th>
                      <Th className="text-right">Placed</Th>
                      <Th className="text-right">Placed %</Th>
                      <Th className="text-right">Offers</Th>
                      <Th className="text-right">Highest</Th>
                      <Th className="text-right">Average</Th>
                      <Th className="text-right">Median</Th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {data.map((r) => (
                      <tr key={r.department_code}>
                        <Td>
                          <p className="font-semibold">{r.department_code}</p>
                          <p className="text-muted-foreground">{r.department_name}</p>
                        </Td>
                        <Td className="text-right">{r.students}</Td>
                        <Td className="text-right">{r.placed}</Td>
                        <Td className="text-right font-semibold">{r.placed_percent}%</Td>
                        <Td className="text-right">{r.offers}</Td>
                        <Td className="text-right">{num(r.highest_ctc_lpa)}</Td>
                        <Td className="text-right">{num(r.average_ctc_lpa)}</Td>
                        <Td className="text-right">{num(r.median_ctc_lpa)}</Td>
                      </tr>
                    ))}
                  </tbody>
                </TableWrap>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </>
  );
}
