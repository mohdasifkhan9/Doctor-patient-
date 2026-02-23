import React, { useState, useEffect } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, ScrollView, ActivityIndicator } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { Colors, Spacing, FontSizes, Radius, Shadows } from '../../src/utils/theme';
import { apiFetch } from '../../src/utils/api';

export default function ConsultationDetailScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const [consultation, setConsultation] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => { fetchConsultation(); }, [id]);

  const fetchConsultation = async () => {
    try {
      const res = await apiFetch(`/api/consultations/${id}`);
      if (res.ok) setConsultation(await res.json());
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  const generatePrescription = async () => {
    try {
      const res = await apiFetch('/api/ai/generate-prescription', {
        method: 'POST',
        body: JSON.stringify({ consultation_id: id }),
      });
      if (res.ok) {
        const data = await res.json();
        router.push(`/consultation/${id}`);
        fetchConsultation();
      }
    } catch (e) { console.error(e); }
  };

  if (loading) {
    return (
      <SafeAreaView style={styles.container}>
        <ActivityIndicator size="large" color={Colors.primary.main} style={{ marginTop: 100 }} />
      </SafeAreaView>
    );
  }

  if (!consultation) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.header}>
          <TouchableOpacity testID="back-btn" onPress={() => router.back()} style={styles.backBtn}>
            <Ionicons name="arrow-back" size={24} color={Colors.text.primary} />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Not Found</Text>
          <View style={{ width: 44 }} />
        </View>
      </SafeAreaView>
    );
  }

  const cr = consultation.clinical_record;

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.header}>
          <TouchableOpacity testID="back-btn" onPress={() => router.back()} style={styles.backBtn}>
            <Ionicons name="arrow-back" size={24} color={Colors.text.primary} />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Consultation</Text>
          <View style={[styles.statusBadge, { backgroundColor: consultation.status === 'completed' ? Colors.status.success + '15' : Colors.status.warning + '15' }]}>
            <Text style={[styles.statusText, { color: consultation.status === 'completed' ? Colors.status.success : Colors.status.warning }]}>
              {consultation.status === 'completed' ? 'Done' : 'Active'}
            </Text>
          </View>
        </View>

        {/* Patient Info */}
        <View style={styles.infoCard}>
          <View style={styles.infoRow}>
            <View style={styles.infoItem}>
              <Text style={styles.infoLabel}>Patient</Text>
              <Text style={styles.infoValue}>{consultation.patient_name || 'Unknown'}</Text>
            </View>
            <View style={styles.infoItem}>
              <Text style={styles.infoLabel}>Date</Text>
              <Text style={styles.infoValue}>{new Date(consultation.created_at).toLocaleDateString()}</Text>
            </View>
          </View>
          <View style={styles.infoRow}>
            <View style={styles.infoItem}>
              <Text style={styles.infoLabel}>Language</Text>
              <Text style={styles.infoValue}>{consultation.language?.toUpperCase() || 'EN'}</Text>
            </View>
            <View style={styles.infoItem}>
              <Text style={styles.infoLabel}>Consent</Text>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
                <Ionicons name={consultation.consent_given ? 'checkmark-circle' : 'close-circle'} size={16}
                  color={consultation.consent_given ? Colors.status.success : Colors.status.error} />
                <Text style={styles.infoValue}>{consultation.consent_given ? 'Given' : 'Pending'}</Text>
              </View>
            </View>
          </View>
        </View>

        {/* Transcript */}
        {consultation.transcript && (
          <View style={styles.section}>
            <View style={styles.sectionHeader}>
              <Ionicons name="chatbubble-ellipses" size={18} color={Colors.primary.main} />
              <Text style={styles.sectionTitle}>Transcript</Text>
            </View>
            <Text style={styles.sectionContent}>{consultation.transcript}</Text>
          </View>
        )}

        {/* Clinical Record */}
        {cr && (
          <>
            {cr.chief_complaint ? (
              <Section icon="alert-circle" title="Chief Complaint" content={cr.chief_complaint} />
            ) : null}
            {cr.history_of_present_illness ? (
              <Section icon="time" title="History of Present Illness" content={cr.history_of_present_illness} />
            ) : null}
            {cr.past_medical_history ? (
              <Section icon="folder" title="Past Medical History" content={cr.past_medical_history} />
            ) : null}
            {cr.examination_findings ? (
              <Section icon="search" title="Examination Findings" content={cr.examination_findings} />
            ) : null}
            {cr.diagnosis ? (
              <Section icon="medkit" title="Diagnosis" content={cr.diagnosis} />
            ) : null}

            {cr.prescription?.length > 0 && (
              <View style={styles.section}>
                <View style={styles.sectionHeader}>
                  <Ionicons name="medical" size={18} color={Colors.primary.main} />
                  <Text style={styles.sectionTitle}>Prescription</Text>
                </View>
                {cr.prescription.map((med: any, i: number) => (
                  <View key={i} style={styles.medItem}>
                    <Text style={styles.medName}>{med.medication || med.name}</Text>
                    <Text style={styles.medDetail}>{med.dosage} | {med.frequency} | {med.duration}</Text>
                  </View>
                ))}
              </View>
            )}

            {cr.follow_up ? (
              <Section icon="calendar" title="Follow-up" content={cr.follow_up} />
            ) : null}
            {cr.additional_notes ? (
              <Section icon="reader" title="Additional Notes" content={cr.additional_notes} />
            ) : null}
          </>
        )}

        {/* Actions */}
        {cr && (
          <TouchableOpacity
            testID="gen-prescription-btn"
            style={styles.actionBtn}
            onPress={generatePrescription}
            activeOpacity={0.7}
          >
            <Ionicons name="document" size={20} color={Colors.primary.contrast} />
            <Text style={styles.actionBtnText}>Generate Prescription</Text>
          </TouchableOpacity>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

function Section({ icon, title, content }: { icon: string; title: string; content: string }) {
  return (
    <View style={styles.section}>
      <View style={styles.sectionHeader}>
        <Ionicons name={icon as any} size={18} color={Colors.primary.main} />
        <Text style={styles.sectionTitle}>{title}</Text>
      </View>
      <Text style={styles.sectionContent}>{content}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: Colors.background.default },
  content: { padding: Spacing.xl, paddingBottom: 100 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: Spacing.xl },
  backBtn: { width: 44, height: 44, borderRadius: Radius.full, backgroundColor: Colors.background.paper, justifyContent: 'center', alignItems: 'center', ...Shadows.sm },
  headerTitle: { fontSize: FontSizes.lg, fontWeight: '700', color: Colors.text.primary },
  statusBadge: { paddingHorizontal: Spacing.m, paddingVertical: Spacing.xs, borderRadius: Radius.full },
  statusText: { fontSize: FontSizes.xs, fontWeight: '600' },
  infoCard: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.xl, padding: Spacing.l,
    marginBottom: Spacing.l, ...Shadows.sm, borderWidth: 1, borderColor: Colors.border.light,
  },
  infoRow: { flexDirection: 'row', marginBottom: Spacing.m },
  infoItem: { flex: 1 },
  infoLabel: { fontSize: FontSizes.xs, color: Colors.text.tertiary, marginBottom: 2 },
  infoValue: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.text.primary },
  section: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, padding: Spacing.l,
    marginBottom: Spacing.m, ...Shadows.sm, borderWidth: 1, borderColor: Colors.border.light,
  },
  sectionHeader: { flexDirection: 'row', alignItems: 'center', gap: Spacing.s, marginBottom: Spacing.s },
  sectionTitle: { fontSize: FontSizes.sm, fontWeight: '700', color: Colors.text.primary },
  sectionContent: { fontSize: FontSizes.sm, color: Colors.text.secondary, lineHeight: 22 },
  medItem: { backgroundColor: Colors.background.subtle, borderRadius: Radius.m, padding: Spacing.m, marginBottom: Spacing.s },
  medName: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.text.primary },
  medDetail: { fontSize: FontSizes.sm, color: Colors.text.secondary, marginTop: 2 },
  actionBtn: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: Spacing.s,
    backgroundColor: Colors.primary.main, borderRadius: Radius.l, paddingVertical: Spacing.l, marginTop: Spacing.m,
  },
  actionBtnText: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.primary.contrast },
});
