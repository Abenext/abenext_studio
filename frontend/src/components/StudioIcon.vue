<script setup>
// Lucide icons (ISC licence), imported individually so the bundle only carries what the shell uses.
import {
	Archive,
	ArchiveRestore,
	ArrowRight,
	ChartLine,
	WandSparkles,
	CircleX,
	CircleCheck,
	Check,
	ChevronDown,
	Copy,
	CircleAlert,
	Database,
	Download,
	ExternalLink,
	Eye,
	FileText,
	Globe,
	History,
	Image,
	Info,
	KeyRound,
	Layers,
	LayoutDashboard,
	LayoutGrid,
	Lock,
	LogOut,
	Menu,
	Palette,
	PanelLeftClose,
	PanelLeftOpen,
	PanelsTopLeft,
	Pencil,
	Play,
	Plug,
	Plus,
	RefreshCw,
	RotateCcw,
	Search,
	ShieldCheck,
	Sparkles,
	Trash2,
	TriangleAlert,
	Upload,
	X,
} from "lucide-vue-next";

const ICONS = {
	KeyRound,
	Archive,
	ArchiveRestore,
	ArrowRight,
	ChartLine,
	WandSparkles,
	CircleX,
	CircleCheck,
	Check,
	ChevronDown,
	Copy,
	CircleAlert,
	Database,
	Download,
	ExternalLink,
	Eye,
	FileText,
	Globe,
	History,
	Image,
	Info,
	Layers,
	LayoutDashboard,
	LayoutGrid,
	Lock,
	LogOut,
	Menu,
	Palette,
	PanelLeftClose,
	PanelLeftOpen,
	PanelsTopLeft,
	Pencil,
	Play,
	Plug,
	Plus,
	RefreshCw,
	RotateCcw,
	Search,
	ShieldCheck,
	Sparkles,
	Trash2,
	TriangleAlert,
	Upload,
	X,
};

const props = defineProps({
	name: { type: String, required: true },
	size: { type: Number, default: 18 },
	strokeWidth: { type: Number, default: 1.8 },
});
</script>

<template>
	<component
		:is="ICONS[props.name] || Info"
		:size="props.size"
		:stroke-width="props.strokeWidth"
		aria-hidden="true"
		focusable="false"
		class="stu-icon"
	/>
</template>
