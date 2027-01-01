import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useParams } from "react-router-dom";
import { Toaster } from "sonner";
import { AiTab } from "@/admin/tabs/AiTab";
import { AnswersReview } from "@/admin/reviews/AnswersReview";
import { ExperimentsTab } from "@/admin/tabs/ExperimentsTab";
import { ExtractionReview } from "@/admin/reviews/ExtractionReview";
import { ProblemsTab } from "@/admin/tabs/ProblemsTab";
import { ProductTab } from "@/admin/tabs/ProductTab";
import { ReviewsTab } from "@/admin/reviews/ReviewsTab";
import { UsageTab } from "@/admin/tabs/UsageTab";
import { AuthProvider } from "@/components/AuthProvider";
import { RequireRole } from "@/auth/RequireRole";
import { PostAuthLanding } from "@/auth/PostAuthLanding";
import { CALLBACK_PATH } from "@/auth/postAuth";
import { IconSprite } from "@/components/IconSprite";
import { useLiveAccents } from "@/hooks/useLiveAccents";
import { LanguageProvider } from "@/i18n/useTranslation";
import Account from "@/account/Account";
import AdminConsole, { MailTab, Narrow } from "@/admin/AdminConsole";
import AdminQueue from "@/admin/reviews/AdminQueue";
import AdminReport from "@/admin/reviews/AdminReport";
import { EventsReview, RunsPage, SourcesReview } from "@/admin/reviews/AdminReview";
import Auth from "@/auth/Auth";
import AuthCallback from "@/auth/AuthCallback";
import Chat from "@/chat/Chat";
import Invite from "@/auth/Invite";
import NotFound from "@/components/NotFound";
import ProOrg from "@/pro/ProOrg";
import ProPrint from "@/pro/ProPrint";
import ProSubmit from "@/pro/ProSubmit";
import Promote from "@/pro/Promote";
import Saved from "@/account/Saved";

/** Its text is long, in five languages, and most visits never open it. */
const Privacy = lazy(() => import("@/components/Privacy"));

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 1 } },
});

function OldReport() {
  const { id = "" } = useParams();
  return <Navigate to={`/admin/reviews/sweeps/${id}`} replace />;
}

export default function App() {
  useLiveAccents();
  return (
    <QueryClientProvider client={queryClient}>
      {/* Mounted above everything and never unmounted: every <Icon> is a
          same-document reference into these symbols. */}
      <IconSprite />
      <LanguageProvider>
        <AuthProvider>
          {/* Nothing is square: the toast is a sheet, 26px, on the app ground. */}
          <Toaster
            theme="dark"
            position="top-center"
            richColors
            toastOptions={{
              // Radius and type only — richColors owns the fill, and red is
              // the one colour an error is allowed.
              className: "!rounded-[26px] !font-sans !text-md",
            }}
          />
          <BrowserRouter
            future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
          >
            <PostAuthLanding />
            <Routes>
              <Route path="/" element={<Chat />} />
              <Route path="/auth" element={<Auth />} />
              <Route path={CALLBACK_PATH} element={<AuthCallback />} />
              <Route path="/account" element={<Account />} />
              {/* Ungated on purpose: an invitation is usually opened by
                  somebody with no account, and the page handles that itself
                  by stashing the destination and sending them to /auth. */}
              <Route path="/invite/:token" element={<Invite />} />
              {/* Open to everybody: how an event gets on laiive, from the
                  welcome's promoter line. The free pro door is at its foot. */}
              <Route path="/promote" element={<Promote />} />
              <Route
                path="/privacy"
                element={
                  <Suspense fallback={<div className="min-h-[100dvh] bg-background" />}>
                    <Privacy />
                  </Suspense>
                }
              />
              <Route path="/pro" element={<ProSubmit />} />
              {/* Gated inside the page, like /pro: a promoter who lands here
                  without the role gets ProSubmit's refusal, which explains how
                  to become one, rather than a bare redirect to the chat. */}
              <Route path="/pro/org" element={<ProOrg />} />
              <Route path="/pro/print" element={<ProPrint />} />
              {/* RequireRole as a sign-in gate rather than a role gate:
                  "user" is the floor, so this refuses nobody who is signed
                  in, and sends anybody else to /auth carrying where they
                  were, so they land back on their list. */}
              <Route
                path="/saved"
                element={
                  <RequireRole minimum="user">
                    <Saved />
                  </RequireRole>
                }
              />
              {/* The role-gated ones. /pro keeps its own
                  refusal screen, which explains how to become a promoter —
                  a redirect would just drop someone on the chat with no clue
                  why. There is nothing to explain about /admin. */}
              <Route
                path="/admin"
                element={
                  <RequireRole minimum="admin">
                    <AdminConsole />
                  </RequireRole>
                }
              >
                <Route index element={<Navigate to="usage" replace />} />
                <Route element={<Narrow />}>
                  <Route path="usage" element={<UsageTab />} />
                  <Route path="ai" element={<AiTab />} />
                  <Route path="experiments" element={<ExperimentsTab />} />
                  {/* The Models tab became Experiments (X4): old links land there. */}
                  <Route path="models" element={<Navigate to="/admin/experiments" replace />} />
                  <Route path="product" element={<ProductTab />} />
                  <Route path="problems" element={<ProblemsTab />} />
                  <Route path="reviews" element={<ReviewsTab />} />
                  <Route path="mail" element={<MailTab />} />
                </Route>
                {/* One item at a time, the whole width. The search sets and the
                    sweep reports read the search service, which runs only on
                    the owner's machine, so they work against the local gateway. */}
                <Route path="reviews/answers/:kind" element={<AnswersReview />} />
                <Route path="reviews/extraction" element={<ExtractionReview />} />
                <Route path="reviews/events" element={<EventsReview />} />
                <Route path="reviews/sources" element={<SourcesReview />} />
                <Route path="reviews/runs" element={<RunsPage />} />
                <Route path="reviews/sweeps" element={<AdminQueue />} />
                <Route path="reviews/sweeps/:id" element={<AdminReport />} />
                {/* The addresses before Reviews (2026-11-13). */}
                <Route path="homework" element={<Navigate to="/admin/reviews" replace />} />
                <Route path="sweeps" element={<Navigate to="/admin/reviews/sweeps" replace />} />
                <Route path="reports/:id" element={<OldReport />} />
                <Route path="review" element={<Navigate to="/admin/reviews/events" replace />} />
              </Route>
              <Route path="*" element={<NotFound />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </LanguageProvider>
    </QueryClientProvider>
  );
}
