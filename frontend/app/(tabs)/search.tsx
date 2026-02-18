import React, { useState } from 'react';
import { View, FlatList, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import SearchBar from '@/components/searchbar';
import PsychiatristCard from '@/components/Card/PsychiatristCard';
import SectionHeader from '@/components/SectionHeader';
import EmptyState from '@/components/EmptyState';

export default function PsychiatristHuntScreen() {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');

  // Mock data - replace with actual API data
  const psychiatrists = [
    {
      id: '1',
      name: 'Dr. Sarah Johnson',
      specialty: 'Clinical Psychologist',
      rating: 4.8,
      location: 'New York, NY',
      imageUrl: undefined,
      availability: 'Available today',
    },
    {
      id: '2',
      name: 'Dr. Michael Chen',
      specialty: 'Psychiatrist',
      rating: 4.9,
      location: 'Los Angeles, CA',
      imageUrl: undefined,
      availability: 'Available tomorrow',
    },
    {
      id: '3',
      name: 'Dr. Emily Rodriguez',
      specialty: 'Therapist',
      rating: 4.7,
      location: 'Chicago, IL',
      imageUrl: undefined,
      availability: 'Available next week',
    },
  ];

  const filteredPsychiatrists = psychiatrists.filter((psychiatrist) =>
    psychiatrist.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    psychiatrist.specialty.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleSearch = (text: string) => {
    setSearchQuery(text);
    // Add search logic here
  };

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Find Doctors" showBack={false} />
      <View className="flex-1">
        {/* Search Header */}
        <View className="px-6 pt-2 pb-4 bg-background">
          <SearchBar
            placeholder="Search by name or specialty..."
            value={searchQuery}
            onChangeText={handleSearch}
            onSearch={handleSearch}
          />
        </View>

        {/* Results */}
        {filteredPsychiatrists.length > 0 ? (
          <FlatList
            data={filteredPsychiatrists}
            keyExtractor={(item) => item.id}
            renderItem={({ item }) => (
              <View className="px-6">
                <PsychiatristCard
                  name={item.name}
                  specialty={item.specialty}
                  rating={item.rating}
                  location={item.location}
                  imageUrl={item.imageUrl}
                  availability={item.availability}
                  onPress={() => router.push(`/psychiatrist/${item.id}` as any)}
                />
              </View>
            )}
            contentContainerStyle={{ paddingVertical: 8 }}
            showsVerticalScrollIndicator={false}
          />
        ) : (
          <EmptyState
            title="No psychiatrists found"
            message="Try adjusting your search criteria"
            icon={<Text className="text-6xl">🔍</Text>}
          />
        )}
      </View>
    </SafeAreaView>
  );
}
