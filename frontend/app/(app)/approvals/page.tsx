"use client";
import Approvals from "@/components/Approvals";
import { Page } from "@/components/ui";
import { useApp } from "@/lib/app";
export default function P() { const { t } = useApp(); return <Page title={t("nav.approvals")} q={t("q.approvals")}><Approvals /></Page>; }
