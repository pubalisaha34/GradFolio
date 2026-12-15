"use client";

/** Selections and offers (FR-R6): every offer the company has made, and its status. */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { EmptyState, ErrorText, OfferStatusBadge, Select, TableWrap, Td, Th, num, shortDate } from "@/components/dashboard/bits";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { jsonInit, type OfferOut, type OfferStatus } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function OffersPage() {
  const { data, error, loading, reload } = useApi<OfferOut[]>("/recruiter/offers");
  const [saveError, setSaveError] = useState<string | null>(null);

  async function setStatus(offer: OfferOut, status: OfferStatus) {
    setSaveError(null);
    try {
      await api(`/recruiter/offers/${offer.offer_id}`, jsonInit("PUT", { status }));
      reload();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save");
    }
  }

  return (
    <>
      <PageHeader title="Offers" subtitle="Record offers from the applicant screen; update the student's answer here." />
      <div className="p-8">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Offers ({data?.length ?? 0})</CardTitle>
            <CardDescription>The placement cell sees the same records.</CardDescription>
          </CardHeader>
          <CardContent>
            {loading && <p className="text-muted-foreground">Loading…</p>}
            <ErrorText>{error || saveError}</ErrorText>
            {data && data.length === 0 && (
              <EmptyState title="No offers yet">Select a shortlisted applicant and choose “Make offer”.</EmptyState>
            )}
            {data && data.length > 0 && (
              <TableWrap>
                <thead className="bg-muted/60">
                  <tr>
                    <Th>Student</Th>
                    <Th>Job</Th>
                    <Th>CTC (LPA)</Th>
                    <Th>Joining</Th>
                    <Th>Status</Th>
                    <Th>Update</Th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {data.map((o) => (
                    <tr key={o.offer_id}>
                      <Td>
                        <p className="font-semibold">{o.student_name}</p>
                        <p className="text-muted-foreground">{o.department_code ?? "–"}</p>
                      </Td>
                      <Td>{o.job_title}</Td>
                      <Td>{num(o.ctc_lpa)}</Td>
                      <Td>{shortDate(o.joining_date)}</Td>
                      <Td>
                        <OfferStatusBadge status={o.status} />
                      </Td>
                      <Td>
                        <Select
                          className="w-36"
                          value={o.status}
                          aria-label={`Status for ${o.student_name}`}
                          onChange={(e) => setStatus(o, e.target.value as OfferStatus)}
                        >
                          <option value="extended">Extended</option>
                          <option value="accepted">Accepted</option>
                          <option value="declined">Declined</option>
                        </Select>
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </TableWrap>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
