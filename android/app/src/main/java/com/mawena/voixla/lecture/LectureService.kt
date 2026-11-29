package com.mawena.voixla.lecture

import android.app.PendingIntent
import android.content.Intent
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.ResolvingDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import com.mawena.voixla.MainActivity
import com.mawena.voixla.VoixlaAppli

/**
 * Lecture des doublages en flux (Range) avec ExoPlayer, dans une MediaSession :
 * commandes sur l'écran verrouillé et dans la notification, lecture qui continue appli fermée.
 * Chaque requête HTTP reçoit l'en-tête `Authorization: Bearer <jeton>`.
 */
@OptIn(UnstableApi::class)
class LectureService : MediaSessionService() {

    private var session: MediaSession? = null

    override fun onCreate() {
        super.onCreate()
        val reglages = (application as VoixlaAppli).reglages
        val http = DefaultHttpDataSource.Factory()
            .setUserAgent("Voix-la-Android")
            .setAllowCrossProtocolRedirects(true)
            .setConnectTimeoutMs(20_000)
            .setReadTimeoutMs(30_000)
        val avecJeton = ResolvingDataSource.Factory(http) { spec ->
            val jeton = reglages.jeton
            if (jeton == null) spec else spec.withAdditionalHeaders(mapOf("Authorization" to "Bearer $jeton"))
        }
        val lecteur = ExoPlayer.Builder(this)
            .setMediaSourceFactory(DefaultMediaSourceFactory(avecJeton))
            .setAudioAttributes(
                AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(),
                true,
            )
            .setHandleAudioBecomingNoisy(true)
            .build()
        val ouvrir = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        session = MediaSession.Builder(this, lecteur).setSessionActivity(ouvrir).build()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = session

    /** Appli balayée hors des récentes : on arrête si rien ne joue. */
    override fun onTaskRemoved(rootIntent: Intent?) {
        val lecteur = session?.player
        if (lecteur == null || !lecteur.playWhenReady || lecteur.mediaItemCount == 0) stopSelf()
    }

    override fun onDestroy() {
        session?.run { player.release(); release() }
        session = null
        super.onDestroy()
    }
}
