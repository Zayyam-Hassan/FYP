import React, { useState, useEffect } from 'react';
import { View, FlatList, RefreshControl, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import ReportCard from '@/components/Card/ReportCard';
import EmptyState from '@/components/EmptyState';
import Loader from '@/components/Loader';
import { reportsService, Report } from '@/services/reports';

export default function ReportsScreen() {
  const router = useRouter();
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReports = async () => {
    try {
      setError(null);
      const response = await reportsService.getReports({
        page: 1,
        limit: 100,
      });
      setReports(response.items);
    } catch (err: any) {
      console.error('Error loading reports:', err);
      setError(err.message || 'Failed to load reports');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    loadReports();
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  const getTypeLabel = (type: string) => {
    const labels: Record<string, string> = {
      lab_report: 'Lab Report',
      ai_summary: 'AI Summary',
      visit_summary: 'Visit Summary',
      other: 'Report',
    };
    return labels[type] || type;
  };

  if (loading && reports.length === 0) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="My Reports" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="My Reports" showBack />
      {error && (
        <View className="mx-6 mt-4 p-4 bg-error/10 rounded-lg">
          <Text className="text-error text-sm">{error}</Text>
        </View>
      )}
      {reports.length > 0 ? (
        <FlatList
          data={reports}
          keyExtractor={(item) => item.id}
          renderItem={({ item }) => (
            <View className="px-6">
              <ReportCard
                title={item.title}
                date={formatDate(item.generated_at)}
                type={getTypeLabel(item.type)}
                preview={
                  typeof item.content === 'object'
                    ? JSON.stringify(item.content).substring(0, 100) + '...'
                    : String(item.content).substring(0, 100) + '...'
                }
                onPress={() => router.push(`/reports/${item.id}`)}
              />
            </View>
          )}
          contentContainerStyle={{ paddingVertical: 8 }}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={handleRefresh} />
          }
        />
      ) : (
        <EmptyState
          title="No Reports"
          message="You don't have any reports yet"
        />
      )}
    </SafeAreaView>
  );
}
