import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, TouchableOpacity, StyleSheet, ScrollView, Alert,
  ActivityIndicator, Platform
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useAudioRecorder, useAudioRecorderState, RecordingPresets, requestRecordingPermissionsAsync } from 'expo-audio';
import { Colors, Spacing, FontSizes, Radius, Shadows, LANGUAGES } from '../../src/utils/theme';
import { apiFetch } from '../../src/utils/api';

export default function NewConsultationScreen() {
  const router = useRouter();
  const [patients, setPatients] = useState<any[]>([]);
  const [selectedPatient, setSelectedPatient] = useState<any>(null);
  const [showPatientPicker, setShowPatientPicker] = useState(false);
  const [selectedLang, setSelectedLang] = useState('en');
  const [showLangPicker, setShowLangPicker] = useState(false);
  const [consentGiven, setConsentGiven] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [transcribing, setTranscribing] = useState(false);
  const [clinicalRecord, setClinicalRecord] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [consultationId, setConsultationId] = useState<string | null>(null);
  const [step, setStep] = useState<'setup' | 'record' | 'review'>('setup');
  const durationInterval = useRef<any>(null);

  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder);

  useEffect(() => {
    fetchPatients();
    return () => {
      if (durationInterval.current) clearInterval(durationInterval.current);
    };
  }, []);

  // Track recording duration
  useEffect(() => {
    if (recorderState.isRecording) {
      setRecordingDuration(Math.round(recorderState.durationMillis / 1000));
    }
  }, [recorderState.durationMillis, recorderState.isRecording]);

  const fetchPatients = async () => {
    try {
      const res = await apiFetch('/api/patients');
      if (res.ok) setPatients(await res.json());
    } catch (e) { console.error(e); }
  };

  const startConsultation = async () => {
    if (!selectedPatient) { Alert.alert('Error', 'Please select a patient'); return; }
    if (!consentGiven) { Alert.alert('Consent Required', 'Patient consent is required to proceed'); return; }

    try {
      const res = await apiFetch('/api/consultations', {
        method: 'POST',
        body: JSON.stringify({
          patient_id: selectedPatient.patient_id,
          language: selectedLang,
          consent_given: consentGiven,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setConsultationId(data.consultation_id);
        setStep('record');
      }
    } catch (e: any) { Alert.alert('Error', e.message); }
  };

  const startRecording = async () => {
    try {
      const permission = await Audio.requestPermissionsAsync();
      if (!permission.granted) {
        Alert.alert('Permission Required', 'Microphone access is needed to record consultations');
        return;
      }
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });
      const { recording: newRecording } = await Audio.Recording.createAsync(
        Audio.RecordingOptionsPresets.HIGH_QUALITY
      );
      setRecording(newRecording);
      setIsRecording(true);
      setRecordingDuration(0);
      durationInterval.current = setInterval(() => {
        setRecordingDuration(prev => prev + 1);
      }, 1000);
    } catch (e) {
      Alert.alert('Error', 'Failed to start recording');
      console.error(e);
    }
  };

  const stopRecording = async () => {
    if (!recording) return;
    try {
      clearInterval(durationInterval.current);
      setIsRecording(false);
      await recording.stopAndUnloadAsync();
      const uri = recording.getURI();
      setRecording(null);

      if (uri) {
        await transcribeAudio(uri);
      }
    } catch (e) {
      console.error('Stop recording error:', e);
    }
  };

  const transcribeAudio = async (uri: string) => {
    setTranscribing(true);
    try {
      const formData = new FormData();
      formData.append('audio', {
        uri: uri,
        type: 'audio/m4a',
        name: 'recording.m4a',
      } as any);
      formData.append('language', selectedLang === 'auto' ? 'en' : selectedLang);

      const res = await apiFetch('/api/ai/transcribe', {
        method: 'POST',
        body: formData,
      });

      if (res.ok) {
        const data = await res.json();
        setTranscript(prev => prev ? `${prev}\n${data.transcript}` : data.transcript);
        // Update consultation transcript
        if (consultationId) {
          await apiFetch(`/api/consultations/${consultationId}`, {
            method: 'PUT',
            body: JSON.stringify({ transcript: transcript ? `${transcript}\n${data.transcript}` : data.transcript }),
          });
        }
      } else {
        const err = await res.json();
        Alert.alert('Transcription Error', err.detail || 'Failed to transcribe');
      }
    } catch (e: any) {
      Alert.alert('Error', e.message || 'Transcription failed');
    } finally {
      setTranscribing(false);
    }
  };

  const generateClinicalRecord = async () => {
    if (!transcript) { Alert.alert('Error', 'No transcript available'); return; }
    setGenerating(true);
    try {
      const res = await apiFetch('/api/ai/generate-clinical-record', {
        method: 'POST',
        body: JSON.stringify({
          transcript,
          language: selectedLang,
          patient_info: selectedPatient,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setClinicalRecord(data.clinical_record);
        // Update consultation
        if (consultationId) {
          await apiFetch(`/api/consultations/${consultationId}`, {
            method: 'PUT',
            body: JSON.stringify({
              transcript,
              clinical_record: data.clinical_record,
              status: 'completed',
            }),
          });
        }
        setStep('review');
      }
    } catch (e: any) { Alert.alert('Error', e.message); }
    finally { setGenerating(false); }
  };

  const generatePrescription = async () => {
    if (!consultationId) return;
    try {
      const res = await apiFetch('/api/ai/generate-prescription', {
        method: 'POST',
        body: JSON.stringify({ consultation_id: consultationId }),
      });
      if (res.ok) {
        Alert.alert('Success', 'Prescription generated successfully');
        router.push(`/consultation/${consultationId}`);
      }
    } catch (e: any) { Alert.alert('Error', e.message); }
  };

  const formatDuration = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m.toString().padStart(2, '0')}:${sec.toString().padStart(2, '0')}`;
  };

  const langName = LANGUAGES.find(l => l.code === selectedLang)?.nativeName || 'English';

  // ========= SETUP STEP =========
  if (step === 'setup') {
    return (
      <SafeAreaView style={styles.container}>
        <ScrollView contentContainerStyle={styles.content}>
          <View style={styles.header}>
            <TouchableOpacity testID="back-btn" onPress={() => router.back()} style={styles.backBtn}>
              <Ionicons name="close" size={24} color={Colors.text.primary} />
            </TouchableOpacity>
            <Text style={styles.headerTitle}>New Consultation</Text>
            <View style={{ width: 44 }} />
          </View>

          {/* Patient Selection */}
          <Text style={styles.label}>Select Patient</Text>
          <TouchableOpacity
            testID="select-patient-btn"
            style={styles.pickerBtn}
            onPress={() => setShowPatientPicker(!showPatientPicker)}
            activeOpacity={0.7}
          >
            <Ionicons name="person" size={20} color={selectedPatient ? Colors.primary.main : Colors.text.tertiary} />
            <Text style={[styles.pickerText, selectedPatient && styles.pickerTextSelected]}>
              {selectedPatient ? selectedPatient.name : 'Choose a patient...'}
            </Text>
            <Ionicons name={showPatientPicker ? 'chevron-up' : 'chevron-down'} size={20} color={Colors.text.tertiary} />
          </TouchableOpacity>
          {showPatientPicker && (
            <View style={styles.pickerDropdown}>
              {patients.length === 0 ? (
                <TouchableOpacity style={styles.pickerItem} onPress={() => router.push('/patient/new')}>
                  <Ionicons name="add-circle" size={20} color={Colors.primary.main} />
                  <Text style={[styles.pickerItemText, { color: Colors.primary.main }]}>Add New Patient</Text>
                </TouchableOpacity>
              ) : (
                patients.map(p => (
                  <TouchableOpacity
                    key={p.patient_id}
                    style={[styles.pickerItem, selectedPatient?.patient_id === p.patient_id && styles.pickerItemSelected]}
                    onPress={() => { setSelectedPatient(p); setShowPatientPicker(false); }}
                  >
                    <Text style={styles.pickerItemText}>{p.name} - {p.age}y, {p.gender}</Text>
                  </TouchableOpacity>
                ))
              )}
            </View>
          )}

          {/* Language Selection */}
          <Text style={[styles.label, { marginTop: Spacing.xl }]}>Conversation Language</Text>
          <TouchableOpacity
            testID="select-language-btn"
            style={styles.pickerBtn}
            onPress={() => setShowLangPicker(!showLangPicker)}
            activeOpacity={0.7}
          >
            <Ionicons name="language" size={20} color={Colors.primary.main} />
            <Text style={[styles.pickerText, styles.pickerTextSelected]}>{langName}</Text>
            <Ionicons name={showLangPicker ? 'chevron-up' : 'chevron-down'} size={20} color={Colors.text.tertiary} />
          </TouchableOpacity>
          {showLangPicker && (
            <View style={styles.pickerDropdown}>
              {LANGUAGES.map(l => (
                <TouchableOpacity
                  key={l.code}
                  style={[styles.pickerItem, selectedLang === l.code && styles.pickerItemSelected]}
                  onPress={() => { setSelectedLang(l.code); setShowLangPicker(false); }}
                >
                  <Text style={styles.pickerItemText}>{l.nativeName} ({l.name})</Text>
                </TouchableOpacity>
              ))}
            </View>
          )}

          {/* Consent */}
          <View style={styles.consentCard}>
            <TouchableOpacity
              testID="consent-checkbox"
              style={styles.consentRow}
              onPress={() => setConsentGiven(!consentGiven)}
              activeOpacity={0.7}
            >
              <View style={[styles.checkbox, consentGiven && styles.checkboxChecked]}>
                {consentGiven && <Ionicons name="checkmark" size={16} color={Colors.primary.contrast} />}
              </View>
              <Text style={styles.consentText}>
                Patient has given consent for recording and AI analysis of this consultation
              </Text>
            </TouchableOpacity>
          </View>

          <TouchableOpacity
            testID="start-consultation-btn"
            style={[styles.startBtn, (!selectedPatient || !consentGiven) && styles.startBtnDisabled]}
            onPress={startConsultation}
            disabled={!selectedPatient || !consentGiven}
            activeOpacity={0.7}
          >
            <Ionicons name="mic" size={24} color={Colors.primary.contrast} />
            <Text style={styles.startBtnText}>Start Consultation</Text>
          </TouchableOpacity>
        </ScrollView>
      </SafeAreaView>
    );
  }

  // ========= RECORD STEP =========
  if (step === 'record') {
    return (
      <SafeAreaView style={styles.container}>
        <ScrollView contentContainerStyle={styles.content}>
          <View style={styles.header}>
            <TouchableOpacity testID="back-from-record" onPress={() => {
              if (transcript) { setStep('review'); } else { router.back(); }
            }} style={styles.backBtn}>
              <Ionicons name="arrow-back" size={24} color={Colors.text.primary} />
            </TouchableOpacity>
            <Text style={styles.headerTitle}>Recording</Text>
            <Text style={styles.langBadge}>{langName}</Text>
          </View>

          <View style={styles.patientInfo}>
            <Text style={styles.patientLabel}>Patient:</Text>
            <Text style={styles.patientName}>{selectedPatient?.name}</Text>
          </View>

          {/* Recording UI */}
          <View style={styles.recordingSection}>
            <View style={[styles.micCircle, isRecording && styles.micCircleActive]}>
              <TouchableOpacity
                testID={isRecording ? 'stop-recording-btn' : 'start-recording-btn'}
                style={[styles.micButton, isRecording && styles.micButtonActive]}
                onPress={isRecording ? stopRecording : startRecording}
                activeOpacity={0.7}
              >
                <Ionicons name={isRecording ? 'stop' : 'mic'} size={40} color={Colors.primary.contrast} />
              </TouchableOpacity>
            </View>
            <Text style={styles.durationText}>{formatDuration(recordingDuration)}</Text>
            <Text style={styles.recordingHint}>
              {isRecording ? 'Recording... Tap to stop' : 'Tap to start recording'}
            </Text>
          </View>

          {transcribing && (
            <View style={styles.processingCard}>
              <ActivityIndicator size="small" color={Colors.primary.main} />
              <Text style={styles.processingText}>Transcribing audio with AI...</Text>
            </View>
          )}

          {transcript ? (
            <View style={styles.transcriptCard}>
              <View style={styles.transcriptHeader}>
                <Text style={styles.transcriptTitle}>Transcript</Text>
                <Ionicons name="document-text" size={18} color={Colors.primary.main} />
              </View>
              <Text style={styles.transcriptText}>{transcript}</Text>
            </View>
          ) : null}

          {transcript && !isRecording && (
            <View style={styles.actionRow}>
              <TouchableOpacity
                testID="record-more-btn"
                style={styles.secondaryBtn}
                onPress={startRecording}
                activeOpacity={0.7}
              >
                <Ionicons name="mic" size={20} color={Colors.primary.main} />
                <Text style={styles.secondaryBtnText}>Record More</Text>
              </TouchableOpacity>
              <TouchableOpacity
                testID="generate-record-btn"
                style={styles.primaryBtn}
                onPress={generateClinicalRecord}
                disabled={generating}
                activeOpacity={0.7}
              >
                {generating ? (
                  <ActivityIndicator size="small" color={Colors.primary.contrast} />
                ) : (
                  <>
                    <Ionicons name="sparkles" size={20} color={Colors.primary.contrast} />
                    <Text style={styles.primaryBtnText}>Generate Clinical Record</Text>
                  </>
                )}
              </TouchableOpacity>
            </View>
          )}
        </ScrollView>
      </SafeAreaView>
    );
  }

  // ========= REVIEW STEP =========
  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.header}>
          <TouchableOpacity testID="back-from-review" onPress={() => router.back()} style={styles.backBtn}>
            <Ionicons name="arrow-back" size={24} color={Colors.text.primary} />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Clinical Record</Text>
          <View style={{ width: 44 }} />
        </View>

        <View style={styles.successBanner}>
          <Ionicons name="checkmark-circle" size={24} color={Colors.status.success} />
          <Text style={styles.successText}>Clinical record generated successfully</Text>
        </View>

        {clinicalRecord && (
          <>
            <RecordSection icon="alert-circle" title="Chief Complaint" content={clinicalRecord.chief_complaint} />
            <RecordSection icon="time" title="History of Present Illness" content={clinicalRecord.history_of_present_illness} />
            <RecordSection icon="folder" title="Past Medical History" content={clinicalRecord.past_medical_history} />
            <RecordSection icon="search" title="Examination Findings" content={clinicalRecord.examination_findings} />
            <RecordSection icon="medkit" title="Diagnosis" content={clinicalRecord.diagnosis} />

            {clinicalRecord.prescription?.length > 0 && (
              <View style={styles.recordSection}>
                <View style={styles.sectionHeaderRow}>
                  <Ionicons name="medical" size={18} color={Colors.primary.main} />
                  <Text style={styles.sectionTitle}>Prescription</Text>
                </View>
                {clinicalRecord.prescription.map((med: any, i: number) => (
                  <View key={i} style={styles.medCard}>
                    <Text style={styles.medName}>{med.medication || med.name}</Text>
                    <Text style={styles.medDetail}>{med.dosage} | {med.frequency} | {med.duration}</Text>
                  </View>
                ))}
              </View>
            )}

            <RecordSection icon="calendar" title="Follow-up" content={clinicalRecord.follow_up} />
            <RecordSection icon="reader" title="Additional Notes" content={clinicalRecord.additional_notes} />
          </>
        )}

        <View style={styles.actionRow}>
          <TouchableOpacity
            testID="generate-prescription-btn"
            style={styles.primaryBtn}
            onPress={generatePrescription}
            activeOpacity={0.7}
          >
            <Ionicons name="document" size={20} color={Colors.primary.contrast} />
            <Text style={styles.primaryBtnText}>Generate Prescription</Text>
          </TouchableOpacity>
        </View>

        <TouchableOpacity
          testID="view-consultation-btn"
          style={styles.secondaryBtn}
          onPress={() => consultationId && router.push(`/consultation/${consultationId}`)}
          activeOpacity={0.7}
        >
          <Text style={styles.secondaryBtnText}>View Full Consultation</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
}

function RecordSection({ icon, title, content }: { icon: string; title: string; content: string }) {
  if (!content) return null;
  return (
    <View style={sectionStyles.section}>
      <View style={sectionStyles.header}>
        <Ionicons name={icon as any} size={18} color={Colors.primary.main} />
        <Text style={sectionStyles.title}>{title}</Text>
      </View>
      <Text style={sectionStyles.content}>{content}</Text>
    </View>
  );
}

const sectionStyles = StyleSheet.create({
  section: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, padding: Spacing.l,
    marginBottom: Spacing.m, ...Shadows.sm, borderWidth: 1, borderColor: Colors.border.light,
  },
  header: { flexDirection: 'row', alignItems: 'center', gap: Spacing.s, marginBottom: Spacing.s },
  title: { fontSize: FontSizes.sm, fontWeight: '700', color: Colors.text.primary },
  content: { fontSize: FontSizes.sm, color: Colors.text.secondary, lineHeight: 22 },
});

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: Colors.background.default },
  content: { padding: Spacing.xl, paddingBottom: 100 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: Spacing.xl },
  backBtn: { width: 44, height: 44, borderRadius: Radius.full, backgroundColor: Colors.background.paper, justifyContent: 'center', alignItems: 'center', ...Shadows.sm },
  headerTitle: { fontSize: FontSizes.lg, fontWeight: '700', color: Colors.text.primary },
  label: { fontSize: FontSizes.sm, fontWeight: '600', color: Colors.text.secondary, marginBottom: Spacing.s },
  pickerBtn: {
    flexDirection: 'row', alignItems: 'center', backgroundColor: Colors.background.paper,
    borderRadius: Radius.l, padding: Spacing.l, borderWidth: 1, borderColor: Colors.border.light,
    gap: Spacing.s, ...Shadows.sm,
  },
  pickerText: { flex: 1, fontSize: FontSizes.base, color: Colors.text.tertiary },
  pickerTextSelected: { color: Colors.text.primary, fontWeight: '500' },
  pickerDropdown: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, marginTop: Spacing.xs,
    borderWidth: 1, borderColor: Colors.border.light, ...Shadows.md, overflow: 'hidden',
  },
  pickerItem: { paddingHorizontal: Spacing.l, paddingVertical: Spacing.m, flexDirection: 'row', alignItems: 'center', gap: Spacing.s },
  pickerItemSelected: { backgroundColor: Colors.primary.main + '10' },
  pickerItemText: { fontSize: FontSizes.base, color: Colors.text.primary },
  consentCard: {
    backgroundColor: Colors.status.info + '08', borderRadius: Radius.l, padding: Spacing.l,
    marginTop: Spacing.xl, borderWidth: 1, borderColor: Colors.status.info + '20',
  },
  consentRow: { flexDirection: 'row', alignItems: 'flex-start', gap: Spacing.m },
  checkbox: {
    width: 24, height: 24, borderRadius: Radius.s, borderWidth: 2,
    borderColor: Colors.border.medium, justifyContent: 'center', alignItems: 'center', marginTop: 2,
  },
  checkboxChecked: { backgroundColor: Colors.primary.main, borderColor: Colors.primary.main },
  consentText: { flex: 1, fontSize: FontSizes.sm, color: Colors.text.secondary, lineHeight: 20 },
  startBtn: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: Spacing.s,
    backgroundColor: Colors.primary.main, borderRadius: Radius.l, paddingVertical: Spacing.l, marginTop: Spacing.xl,
  },
  startBtnDisabled: { opacity: 0.5 },
  startBtnText: { fontSize: FontSizes.lg, fontWeight: '600', color: Colors.primary.contrast },
  langBadge: { fontSize: FontSizes.sm, fontWeight: '600', color: Colors.primary.main, backgroundColor: Colors.primary.main + '10', paddingHorizontal: Spacing.m, paddingVertical: Spacing.xs, borderRadius: Radius.full },
  patientInfo: { flexDirection: 'row', alignItems: 'center', gap: Spacing.s, marginBottom: Spacing.xl },
  patientLabel: { fontSize: FontSizes.sm, color: Colors.text.tertiary },
  patientName: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.text.primary },
  recordingSection: { alignItems: 'center', paddingVertical: Spacing.xxl },
  micCircle: {
    width: 140, height: 140, borderRadius: 70, backgroundColor: Colors.primary.main + '10',
    justifyContent: 'center', alignItems: 'center',
  },
  micCircleActive: { backgroundColor: Colors.status.error + '15' },
  micButton: {
    width: 96, height: 96, borderRadius: 48, backgroundColor: Colors.primary.main,
    justifyContent: 'center', alignItems: 'center', ...Shadows.md,
  },
  micButtonActive: { backgroundColor: Colors.status.error },
  durationText: { fontSize: FontSizes.xxxl, fontWeight: '700', color: Colors.text.primary, marginTop: Spacing.l },
  recordingHint: { fontSize: FontSizes.sm, color: Colors.text.tertiary, marginTop: Spacing.s },
  processingCard: {
    flexDirection: 'row', alignItems: 'center', gap: Spacing.m, backgroundColor: Colors.primary.main + '08',
    borderRadius: Radius.l, padding: Spacing.l, marginBottom: Spacing.m,
  },
  processingText: { fontSize: FontSizes.sm, color: Colors.primary.main, fontWeight: '500' },
  transcriptCard: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, padding: Spacing.l,
    marginBottom: Spacing.l, ...Shadows.sm, borderWidth: 1, borderColor: Colors.border.light,
  },
  transcriptHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: Spacing.s },
  transcriptTitle: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.text.primary },
  transcriptText: { fontSize: FontSizes.sm, color: Colors.text.secondary, lineHeight: 22 },
  actionRow: { flexDirection: 'row', gap: Spacing.m, marginTop: Spacing.l, marginBottom: Spacing.m },
  primaryBtn: {
    flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: Spacing.s,
    backgroundColor: Colors.primary.main, borderRadius: Radius.l, paddingVertical: Spacing.l,
  },
  primaryBtnText: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.primary.contrast },
  secondaryBtn: {
    flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: Spacing.s,
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, paddingVertical: Spacing.l,
    borderWidth: 1, borderColor: Colors.border.light,
  },
  secondaryBtnText: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.primary.main },
  successBanner: {
    flexDirection: 'row', alignItems: 'center', gap: Spacing.s,
    backgroundColor: Colors.status.success + '10', borderRadius: Radius.l, padding: Spacing.l, marginBottom: Spacing.xl,
  },
  successText: { fontSize: FontSizes.sm, fontWeight: '600', color: Colors.status.success },
  recordSection: {
    backgroundColor: Colors.background.paper, borderRadius: Radius.l, padding: Spacing.l,
    marginBottom: Spacing.m, ...Shadows.sm, borderWidth: 1, borderColor: Colors.border.light,
  },
  sectionHeaderRow: { flexDirection: 'row', alignItems: 'center', gap: Spacing.s, marginBottom: Spacing.m },
  sectionTitle: { fontSize: FontSizes.sm, fontWeight: '700', color: Colors.text.primary },
  medCard: { backgroundColor: Colors.background.subtle, borderRadius: Radius.m, padding: Spacing.m, marginBottom: Spacing.s },
  medName: { fontSize: FontSizes.base, fontWeight: '600', color: Colors.text.primary },
  medDetail: { fontSize: FontSizes.sm, color: Colors.text.secondary, marginTop: 2 },
});
