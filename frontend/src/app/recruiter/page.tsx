"use client";

import { PageHeader } from "@/components/app-shell";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";

/** Placeholder: job posting and the ranked applicant list come in a later step. */
export default function RecruiterHome() {
  const { user } = useAuth();
  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name}`} subtitle="Recruiter dashboard" />
      <div className="p-8">
        <Card>
          <CardContent className="text-muted-foreground">
            Posting jobs and reviewing ranked applicants will be available here in a later version.
          </CardContent>
        </Card>
      </div>
    </>
  );
}
