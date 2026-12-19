"use client";

import React, { createContext, useContext, useState, useCallback, ReactNode } from "react";
import { useProjects } from "@/api/hooks";
import type { ProjectRead } from "@/api";

interface ProjectContextType {
  currentProject: ProjectRead | null;
  setCurrentProject: (project: ProjectRead | null) => void;
  projects: ProjectRead[];
  projectsLoading: boolean;
  projectsError: Error | null;
  refetchProjects: () => Promise<void>;
}

const ProjectContext = createContext<ProjectContextType | undefined>(undefined);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const [currentProject, setCurrentProject] = useState<ProjectRead | null>(null);
  
  const { data: projects = [], loading: projectsLoading, error: projectsError, refetch: refetchProjects } = useProjects(1, 100);
  
  // Auto-select first project if none selected
  const handleSetCurrentProject = useCallback((project: ProjectRead | null) => {
    setCurrentProject(project);
  }, []);

  return (
    <ProjectContext.Provider value={{
      currentProject,
      setCurrentProject: handleSetCurrentProject,
      projects,
      projectsLoading,
      projectsError,
      refetchProjects,
    }}>
      {children}
    </ProjectContext.Provider>
  );
}

export function useProjectContext() {
  const context = useContext(ProjectContext);
  if (!context) {
    throw new Error("useProjectContext must be used within a ProjectProvider");
  }
  return context;
}

export function useCurrentProject() {
  const { currentProject } = useProjectContext();
  return currentProject;
}