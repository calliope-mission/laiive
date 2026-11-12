import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "sonner";
import { AiTab } from "@/admin/AiTab";
import { HomeworkTab } from "@/admin/HomeworkTab";
import { ExperimentsTab } from "@/admin/ExperimentsTab";
import { ProblemsTab } from "@/admin/ProblemsTab";
import { ProductTab } from "@/admin/ProductTab";
import { UsageTab } from "@/admin/UsageTab";
import { AuthProvider } from "@/auth/AuthProvider";
import { RequireRole } from "@/auth/RequireRole";
import { PostAuthLanding } from "@/auth/PostAuthLanding";
import { CALLBACK_PATH } from "@/auth/postAuth";
import { IconSprite } from "@/components/IconSprite";
import { useLiveAccents } from "@/hooks/useLiveAccents";
import { LanguageProvider } from "@/i18n/useTranslation";
import Account from "@/pages/Account";
import AdminConsole, { MailTab } from "@/pages/AdminConsole";
import AdminQueue from "@/pages/AdminQueue";
import AdminReport from "@/pages/AdminReport";
import AdminReview from "@/pages/AdminReview";
import Auth from "@/pages/Auth";
import AuthCallback from "@/pages/AuthCallback";
import Chat from "@/pages/Chat";
import Invite from "@/pages/Invite";
import NotFound from "@/pages/NotFound";
import ProOrg from "@/pages/ProOrg";
import ProPrint from "@/pages/ProPrint";
import ProSubmit from "@/pages/ProSubmit";
import Promote from "@/pages/Promote";
import Saved from "@/pages/Saved";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 1 } },
});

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
                <Route path="usage" element={<UsageTab />} />
                <Route path="ai" element={<AiTab />} />
                <Route path="experiments" element={<ExperimentsTab />} />
                {/* The Models tab became Experiments (X4): old links land there. */}
                <Route path="models" element={<Navigate to="../experiments" replace />} />
                <Route path="product" element={<ProductTab />} />
                <Route path="problems" element={<ProblemsTab />} />
                <Route path="homework" element={<HomeworkTab />} />
                <Route path="mail" element={<MailTab />} />
              </Route>
              {/* The sweep queue: its numbers come from the search service,
                  which runs only on the owner's machine, so it works against
                  the local gateway alone. */}
              <Route
                path="/admin/sweeps"
                element={
                  <RequireRole minimum="admin">
                    <AdminQueue />
                  </RequireRole>
                }
              />
              <Route
                path="/admin/reports/:id"
                element={
                  <RequireRole minimum="admin">
                    <AdminReport />
                  </RequireRole>
                }
              />
              {/* The discovery pipeline's review queue, runs and sources:
                  the same local-only search service as the sweeps. */}
              <Route
                path="/admin/review"
                element={
                  <RequireRole minimum="admin">
                    <AdminReview />
                  </RequireRole>
                }
              />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </LanguageProvider>
    </QueryClientProvider>
  );
}
