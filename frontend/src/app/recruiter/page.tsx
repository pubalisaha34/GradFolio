"use client";

import Link from "next/link";

import { PageHeader } from "@/components/app-shell";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";

/** Recruiter home. Job posting is under /recruiter/jobs; the ranked applicant list is a separate screen. */
export default function RecruiterHome() {
  const { user } = useAuth();
  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name}`} subtitle="Recruiter dashboard" />
      <div className="p-8">
        <Card>
          <CardContent className="text-muted-foreground">
            Post and manage your jobs under{" "}
            <Link href="/recruiter/jobs" className="text-primary hover:underline">
              Jobs
            </Link>
            . Students see their eligibility and match score for every open job.
          </CardContent>
        </Card>
      </div>
    </>
  );
}
