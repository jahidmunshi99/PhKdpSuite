import { redirect } from "next/navigation";
import { Sidebar } from "@/components/sidebar";
import { getCurrentUser, isAdmin } from "@/lib/auth";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  // proxy.ts already bounced a visitor with no session cookie to /login (optimistic check,
  // no backend call). This is the real check: the token might be expired, or the account
  // might have been deactivated by an admin since it was issued -- either way getCurrentUser()
  // calls the backend's /api/auth/me and returns null if it's no longer valid.
  const user = await getCurrentUser();
  if (!user) redirect("/login");

  return (
    <div className="min-h-screen flex flex-col md:flex-row">
      <Sidebar user={user} isAdmin={isAdmin(user)} />
      <div className="flex-1 min-w-0 px-4 py-6 pt-20 md:px-10 md:py-8 md:pt-8 flex flex-col gap-5 overflow-x-hidden">
        {children}
      </div>
    </div>
  );
}
