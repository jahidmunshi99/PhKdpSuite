import { Sidebar } from "@/components/sidebar";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex">
      <Sidebar />
      <div className="flex-1 min-w-0 px-10 py-8 flex flex-col gap-5 overflow-x-hidden">
        {children}
      </div>
    </div>
  );
}
