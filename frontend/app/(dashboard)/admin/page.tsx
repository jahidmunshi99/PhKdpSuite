import { redirect } from "next/navigation";
import { getCurrentUser, isAdmin } from "@/lib/auth";
import { AdminUsersTable } from "@/components/admin-users-table";

export default async function AdminPage() {
  // The (dashboard) layout already requires a signed-in user; this page additionally
  // requires an owner/admin role. getCurrentUser() is cache()'d so this doesn't re-hit the
  // backend -- it reuses the same call the layout already made for this request.
  const user = await getCurrentUser();
  if (!user) redirect("/login");
  if (!isAdmin(user)) redirect("/keyword-research");

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Admin</div>
        <div className="text-sub text-sm mt-0.5">
          Every account on this install. Change a role or plan, or deactivate an account.
        </div>
      </div>

      <AdminUsersTable currentUserId={user.id} />
    </>
  );
}
