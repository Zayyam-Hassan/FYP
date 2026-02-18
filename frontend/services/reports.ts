/**
 * Reports API service
 */
import { apiClient } from './api';

export interface Report {
  id: string;
  patient_id: string;
  title: string;
  type: 'lab_report' | 'ai_summary' | 'visit_summary' | 'other';
  content: Record<string, any>;
  generated_at: string;
  generated_by?: string;
  attachment_url?: string;
  created_at: string;
  updated_at: string;
}

export interface ReportCreate {
  patient_id: string;
  title: string;
  type: 'lab_report' | 'ai_summary' | 'visit_summary' | 'other';
  content: Record<string, any>;
  attachment_url?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

class ReportsService {
  async createReport(data: ReportCreate): Promise<Report> {
    return await apiClient.post<Report>('/reports', data);
  }

  async getReports(params?: {
    patient_id?: string;
    type?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedResponse<Report>> {
    const queryParams = new URLSearchParams();
    if (params?.patient_id) queryParams.append('patient_id', params.patient_id);
    if (params?.type) queryParams.append('type', params.type);
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString();
    return await apiClient.get<PaginatedResponse<Report>>(
      `/reports${query ? `?${query}` : ''}`
    );
  }

  async getReport(reportId: string): Promise<Report> {
    return await apiClient.get<Report>(`/reports/${reportId}`);
  }

  async updateReport(reportId: string, data: Partial<ReportCreate>): Promise<Report> {
    return await apiClient.put<Report>(`/reports/${reportId}`, data);
  }

  async deleteReport(reportId: string): Promise<void> {
    await apiClient.delete(`/reports/${reportId}`);
  }
}

export const reportsService = new ReportsService();


