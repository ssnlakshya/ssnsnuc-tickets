import { WorkspaceShell } from "@/components/WorkspaceShell";

export default function OperationsLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceShell mode="operations">{children}</WorkspaceShell>;
}
